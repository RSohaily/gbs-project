import asyncio
import io
import json
import logging
import os
import re
import tempfile
import uuid
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import gis_data as G  # noqa: E402
import ml  # noqa: E402

client = AsyncIOMotorClient(os.environ['MONGO_URL'])
db = client[os.environ['DB_NAME']]
log = logging.getLogger("arsa")
logging.basicConfig(level=logging.INFO)

INDEXES: dict[str, list[IndexModel]] = {
    "listings": [IndexModel([("id", ASCENDING)], name="id", unique=True)],
    "model_versions": [IndexModel([("version", DESCENDING)], name="version_desc", unique=True)],
}

app = FastAPI(title="Çankaya Arsa Değerleme KDS")
api = APIRouter(prefix="/api")
STATE = {"engine": None, "status": {"running": False, "stage": "Başlatılıyor", "error": None, "started_at": None}}
LISTING_COLS = ["id", "ilan_no", "url", "lat", "lon", "mahalle", "semt", "fiyat_tl", "alan_m2", "imar", "emsal", "gabari", "tapu",
                "kimden", "ilan_tarihi", "baslik", "ada", "parsel", "uyari", "doldurulan", "kaynak"]
REQUIRED = ["lat", "lon", "fiyat_tl", "alan_m2", "imar", "emsal", "gabari", "tapu", "ilan_tarihi"]
OPTIONAL_TEXT = ["ilan_no", "url", "mahalle", "semt", "kimden", "baslik", "uyari", "doldurulan"]


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:
                log.error("ensure_indexes(%s): %s", collection, exc)


def eng() -> ml.Engine:
    if STATE["engine"] is None:
        raise HTTPException(503, "Model hazırlanıyor, lütfen birkaç saniye sonra tekrar deneyin.")
    return STATE["engine"]


def label_for(ratio):
    return "Ucuz" if ratio < 0.85 else ("Pahalı" if ratio > 1.15 else "Makul")


def clean(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, np.integer):
        return int(v)
    return v


def records(df):
    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]


# ---------- data loading / training ----------
async def load_listings_df():
    docs = await db.listings.find({}, {"_id": 0}).to_list(100000)
    return pd.DataFrame(docs)


async def seed_field_data(replace=False):
    if replace:
        await db.listings.delete_many({})
    df = G.load_field_listings()
    df["id"] = [str(uuid.uuid4()) for _ in range(len(df))]
    for c in ["ilan_no", "url", "mahalle", "semt", "imar", "tapu", "kimden", "baslik", "uyari", "doldurulan"]:
        df[c] = df[c].fillna("").astype(str)
    await db.listings.insert_many(records(df[LISTING_COLS]))


async def run_training():
    st = STATE["status"]
    st.update(running=True, stage="Veri okunuyor", error=None, started_at=datetime.now(timezone.utc).isoformat())
    try:
        df = await load_listings_df()
        if len(df) < 30:
            raise ValueError("Eğitim için en az 30 geçerli ilan gerekir.")
        last = await db.model_versions.find_one({}, {"_id": 0}, sort=[("version", -1)])
        version = (last["version"] + 1) if last else 1
        prev = {"version": last["version"], "best_model": last["best_model"], "results": last["results"],
                "n_samples": last["n_samples"]} if last else None
        st["stage"] = "Modeller eğitiliyor (RF, XGBoost, LightGBM – mekânsal CV)"
        report = await asyncio.to_thread(ml.train_pipeline, df, version, prev, log.info)
        st["stage"] = "Değer haritası ve endeks üretiliyor"
        engine = await asyncio.to_thread(ml.Engine, version)
        await db.model_versions.insert_one({k: report[k] for k in ["version", "trained_at", "best_model", "results", "n_samples", "data_source", "train_seconds"]}
                                           | {"median_m2": engine.median})
        STATE["engine"] = engine
        st.update(stage="Tamamlandı", last_version=version)
    except Exception as exc:  # surfaced to UI
        log.exception("training failed")
        st.update(error=str(exc), stage="Hata")
    finally:
        st["running"] = False


async def bootstrap():
    await ensure_indexes()
    if await db.listings.count_documents({}) == 0:
        await seed_field_data()
    last = await db.model_versions.find_one({}, {"_id": 0}, sort=[("version", -1)])
    if last and (ml.ART / f"v{last['version']}" / "model.joblib").exists():
        STATE["engine"] = await asyncio.to_thread(ml.Engine, last["version"])
        STATE["status"].update(stage="Hazır", last_version=last["version"])
    else:
        await run_training()


# ---------- schemas ----------
class Parcel(BaseModel):
    lat: float
    lon: float
    alan_m2: float = Field(default=G.DEFAULT_PARCEL["alan_m2"], gt=0)
    imar: str = G.DEFAULT_PARCEL["imar"]
    emsal: float = Field(default=G.DEFAULT_PARCEL["emsal"], ge=0, le=5)
    gabari: float = Field(default=G.DEFAULT_PARCEL["gabari"], ge=0, le=60)
    tapu: str = G.DEFAULT_PARCEL["tapu"]


class PriceCheck(Parcel):
    fiyat_tl: float = Field(gt=0)


class Point(BaseModel):
    lat: float
    lon: float


class Scenario(BaseModel):
    emsal: float = Field(default=G.DEFAULT_PARCEL["emsal"], ge=0.05, le=3)
    emsal_zone: Optional[Point] = None
    emsal_radius_km: float = Field(default=1.5, gt=0, le=20)
    stations: List[Point] = []
    parks: List[Point] = []


def parcel_df(p: Parcel):
    if p.imar not in G.IMAR:
        raise HTTPException(422, f"Geçersiz imar durumu: {p.imar}")
    if p.tapu not in G.TAPU:
        raise HTTPException(422, f"Geçersiz tapu durumu: {p.tapu}")
    if not G.in_study_area([p.lat], [p.lon])[0]:
        raise HTTPException(422, "Konum çalışma alanının (Çankaya ilçesi) dışında.")
    if G.in_lake([p.lat], [p.lon])[0]:
        raise HTTPException(422, "Seçilen konum su yüzeyi üzerinde; lütfen kara üzerinde bir nokta seçin.")
    return pd.DataFrame([p.model_dump(include={"lat", "lon", "alan_m2", "imar", "emsal", "gabari", "tapu"})])


def valuate(p: Parcel):
    e = eng()
    df = parcel_df(p)
    pred, X = e.predict_df(df)
    v = float(pred[0])
    return e, df, {"pred_m2": v, "pred_total": v * p.alan_m2, "index": v / e.median * 100,
                   "value_class": ml.value_class(v), "factors": e.explain(X),
                   "features": {k: clean(X.iloc[0][k]) for k in G.FEATURES}, "model_version": e.version,
                   "model_name": e.report["best_model"]}


def listing_view(e: ml.Engine):
    d = e.data.copy()
    d["imar"] = G.norm_cat(d["imar"], G.IMAR)
    d["tapu"] = G.norm_cat(d["tapu"], G.TAPU)
    d["fiyat_m2"] = d["fiyat_tl"] / d["alan_m2"]
    d["ratio"] = d["fiyat_m2"] / d["pred_m2"]
    d["label"] = d["ratio"].map(label_for)
    d["value_class"] = d["pred_m2"].map(ml.value_class)
    return d


# ---------- routes ----------
@api.get("/")
async def root():
    return {"message": "Çankaya Arsa Değerleme KDS API"}


@api.get("/meta")
async def meta():
    e = STATE["engine"]
    total = await db.listings.count_documents({})
    field = await db.listings.count_documents({"kaynak": "saha"})
    return {
        "bbox": G.BBOX, "center": G.CENTER, "imar": list(G.IMAR), "tapu": list(G.TAPU), "kimden": G.KIMDEN,
        "default_parcel": G.DEFAULT_PARCEL, "feature_info": G.FEATURE_INFO,
        "value_classes": [{"min": a, "max": b if b < 1e11 else None, "color": c, "label": l} for a, b, c, l in ml.VALUE_CLASSES],
        "index_classes": [{"min": a, "max": b if b < 1e11 else None, "color": c, "label": l} for a, b, c, l in ml.INDEX_CLASSES],
        "value_stops": [{"value": v, "color": "#%02x%02x%02x" % c} for v, c in ml.VALUE_STOPS],
        "status": STATE["status"], "ready": e is not None,
        "model": None if e is None else {"version": e.version, "best_model": e.report["best_model"], "trained_at": e.report["trained_at"],
                                          "metrics": e.report["results"][e.report["best_model"]], "median_m2": e.median,
                                          "n_samples": e.report["n_samples"], "data_source": e.report["data_source"]},
        "dataset": {"total": total, "field": field, "uploaded": total - field},
        "grid": {"resolution_m": 100, "shape": None if e is None else list(e.grid.shape)},
    }


@api.get("/context")
async def context():
    feats = [{"type": "Feature", "properties": {"kind": "boundary", "name": "Çankaya ilçe sınırı"}, "geometry": G.VEC["boundary"]}]
    for n, m in G.MAHALLELER.items():
        if m.get("geometry") and m["geometry"]["type"] in ("Polygon", "MultiPolygon"):
            feats.append({"type": "Feature", "properties": {"kind": "mahalle", "name": n}, "geometry": m["geometry"]})
    for kind, items in G.POIS.items():
        for n, la, lo in items:
            feats.append({"type": "Feature", "properties": {"kind": kind, "name": n}, "geometry": {"type": "Point", "coordinates": [lo, la]}})
    return {"type": "FeatureCollection", "features": feats}


@api.get("/listings")
async def listings(imar: Optional[str] = None, value_class: Optional[int] = None):
    d = listing_view(eng())
    if imar:
        d = d[d["imar"].isin(imar.split(","))]
    if value_class is not None:
        d = d[d["value_class"] == value_class]
    cols = ["id", "lat", "lon", "mahalle", "semt", "baslik", "fiyat_tl", "alan_m2", "fiyat_m2", "imar", "emsal", "gabari", "tapu",
            "kimden", "ilan_tarihi", "kaynak", "pred_m2", "ratio", "label", "value_class", "index"]
    return records(d[cols])


@api.get("/layers/{kind}.png")
async def layer(kind: str, v: Optional[str] = None):
    e = eng()
    if kind == "value":
        png = ml.render_value(e.grid, e.mask)
    elif kind == "index":
        png = ml.render_classes(e.index, e.mask, ml.INDEX_CLASSES)
    elif kind in e.scenarios:
        png = e.scenarios[kind]
    else:
        raise HTTPException(404, "Katman bulunamadı")
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=3600"})


@api.post("/predict")
async def predict(p: Parcel):
    _, _, out = valuate(p)
    return out


@api.post("/price-check")
async def price_check(p: PriceCheck):
    e, df, out = valuate(p)
    ask_m2 = p.fiyat_tl / p.alan_m2
    ratio = ask_m2 / out["pred_m2"]
    d = listing_view(e)
    x, y = G.to_km(d["lat"].values, d["lon"].values)
    px, py = G.to_km(p.lat, p.lon)
    d["dist_km"] = np.hypot(x - px, y - py)
    same = d[d["imar"] == p.imar]
    comps = (same if len(same) >= 5 else d).nsmallest(5, "dist_km")
    return out | {"asking_m2": ask_m2, "asking_total": p.fiyat_tl, "ratio": ratio, "diff_pct": (ratio - 1) * 100,
                  "label": label_for(ratio), "band": {"low_m2": out["pred_m2"] * 0.85, "high_m2": out["pred_m2"] * 1.15},
                  "comparables": records(comps[["mahalle", "imar", "alan_m2", "fiyat_m2", "pred_m2", "dist_km", "ilan_tarihi", "lat", "lon"]])}


@api.get("/search")
async def search(budget_max: Optional[float] = None, budget_min: Optional[float] = None, area_min: Optional[float] = None,
                 area_max: Optional[float] = None, imar: Optional[str] = None, limit: int = Query(60, le=500)):
    d = listing_view(eng())
    if budget_max:
        d = d[d["fiyat_tl"] <= budget_max]
    if budget_min:
        d = d[d["fiyat_tl"] >= budget_min]
    if area_min:
        d = d[d["alan_m2"] >= area_min]
    if area_max:
        d = d[d["alan_m2"] <= area_max]
    if imar:
        d = d[d["imar"].isin(imar.split(","))]
    d = d.sort_values("ratio")
    d["best"] = False
    d.loc[d.index[:5], "best"] = d["ratio"].iloc[:5] < 1
    d["saving_tl"] = (d["pred_m2"] - d["fiyat_m2"]) * d["alan_m2"]
    cols = ["id", "lat", "lon", "mahalle", "fiyat_tl", "alan_m2", "fiyat_m2", "imar", "emsal", "gabari", "tapu", "kimden",
            "ilan_tarihi", "pred_m2", "ratio", "label", "best", "saving_tl"]
    return {"count": int(len(d)), "results": records(d[cols].head(limit))}


@api.post("/scenario")
async def scenario(s: Scenario):
    e = eng()
    st = [(p.lat, p.lon) for p in s.stations]
    pk = [(p.lat, p.lon) for p in s.parks]

    def compute():
        sp = e.grid_spatial.copy()
        lat, lon = e.LAT.ravel(), e.LON.ravel()
        if st:
            sp["dist_metro_km"] = np.minimum(sp["dist_metro_km"].values, G.dist_points(lat, lon, st))
        if pk:
            sp["dist_park_km"] = np.minimum(sp["dist_park_km"].values, G.dist_points(lat, lon, pk))
        emsal = np.full(len(sp), G.DEFAULT_PARCEL["emsal"])
        if s.emsal_zone:
            zone = G.dist_points(lat, lon, [(s.emsal_zone.lat, s.emsal_zone.lon)]) <= s.emsal_radius_km
            emsal[zone] = s.emsal
        else:
            emsal[:] = s.emsal
        new = e.predict_grid(sp, emsal)
        delta = (new / e.grid - 1) * 100
        L = listing_view(e)
        Ls = L.copy()
        if s.emsal != G.DEFAULT_PARCEL["emsal"]:
            build = ~Ls["imar"].isin(["Tarla"])
            if s.emsal_zone:
                build &= G.dist_points(Ls["lat"].values, Ls["lon"].values, [(s.emsal_zone.lat, s.emsal_zone.lon)]) <= s.emsal_radius_km
            Ls.loc[build, "emsal"] = s.emsal
        Xl = G.build_features(Ls, st, pk)
        newp = np.exp(e.model.predict(Xl))
        L["new_pred_m2"] = newp
        L["change_pct"] = (newp / L["pred_m2"] - 1) * 100
        return new, delta, L

    new, delta, L = await asyncio.to_thread(compute)
    valid = ~e.mask
    sid = "scn_" + uuid.uuid4().hex[:10]
    if len(e.scenarios) > 20:
        e.scenarios.pop(next(iter(e.scenarios)))
    e.scenarios[sid] = ml.render_delta(delta, e.mask)
    affected = valid & (np.abs(delta) >= 1)
    top = L.reindex(L["change_pct"].abs().sort_values(ascending=False).index).head(10)
    return {"id": sid, "image": f"/api/layers/{sid}.png",
            "stats": {"mean_change_pct": float(delta[valid].mean()), "max_change_pct": float(delta[valid].max()),
                      "min_change_pct": float(delta[valid].min()), "affected_km2": float(affected.sum() * 0.01),
                      "affected_mean_pct": float(delta[affected].mean()) if affected.any() else 0.0,
                      "base_median_m2": e.median, "new_median_m2": float(np.median(new[valid])),
                      "listings_mean_change_pct": float(L["change_pct"].mean())},
            "top_listings": records(top[["id", "mahalle", "imar", "lat", "lon", "pred_m2", "new_pred_m2", "change_pct"]])}


@api.get("/imagery/meta")
async def imagery_meta():
    return G.S2_META


@api.get("/imagery/rgb.jpg")
async def imagery_rgb():
    return Response((G.DATA / "sentinel2_rgb.jpg").read_bytes(), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@api.get("/rapor/{name}")
async def rapor(name: str):
    files = {"BSM419_Rapor_Rukhsar_Sohaily.docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             "BSM419_Rapor_Rukhsar_Sohaily.pdf": "application/pdf",
             "BSM419_Sunum_Rukhsar_Sohaily.pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
    path = ROOT_DIR / "reports" / name
    if name not in files or not path.exists():
        raise HTTPException(404, "Rapor bulunamadı")
    return attach(path.read_bytes(), files[name], name)


@api.get("/model/report")
async def model_report():
    e = eng()
    return e.report | {"median_m2": e.median, "feature_info": G.FEATURE_INFO}


@api.get("/versions")
async def versions():
    return await db.model_versions.find({}, {"_id": 0}).sort("version", -1).to_list(100)


@api.get("/dataset")
async def dataset():
    df = await load_listings_df()
    e = STATE["engine"]
    summary = {"total": int(len(df)), "field": int((df.get("kaynak") == "saha").sum()) if len(df) else 0,
               "imar_counts": df["imar"].value_counts().to_dict() if len(df) else {},
               "mahalle_counts": df["mahalle"].fillna("—").value_counts().head(15).to_dict() if len(df) else {},
               "median_m2": float((df["fiyat_tl"] / df["alan_m2"]).median()) if len(df) else None,
               "trained_rows": None if e is None else e.report["cleaning"]["ham_ilan"],
               "missing": {c: int((df[c].isna() | (df[c].astype(str) == "")).sum()) for c in ["imar", "emsal", "gabari", "tapu", "kimden"] if c in df},
               "cleaning": None if e is None else e.report["cleaning"]}
    preview = df.drop(columns=["url", "ilan_no", "baslik"], errors="ignore").head(25)
    return {"summary": summary, "preview": records(preview)}


# ---------- upload ----------
ALIASES = {"enlem": "lat", "latitude": "lat", "y": "lat", "boylam": "lon", "longitude": "lon", "lng": "lon", "x": "lon",
           "fiyat": "fiyat_tl", "price": "fiyat_tl", "m2": "alan_m2", "alan": "alan_m2", "metrekare": "alan_m2",
           "imar_durumu": "imar", "tapu_durumu": "tapu", "tarih": "ilan_tarihi", "ilan_no.": "ilan_no", "link": "url"}
PII = ["telefon", "phone", "tel", "satici", "satıcı", "isim", "ad_soyad", "adsoyad", "name", "e-posta", "email"]
IMAR_NORM = {"konut": "Konut", "villa": "Villa", "ticari": "Ticari", "ticari+konut": "Ticari+Konut", "konut+ticari": "Ticari+Konut",
             "ticari + konut": "Ticari+Konut", "sanayi": "Sanayi", "tarla": "Tarla", "tarım": "Tarla", "tarim": "Tarla"}
TAPU_NORM = {"müstakil": "Müstakil", "mustakil": "Müstakil", "müstakil tapulu": "Müstakil", "hisseli": "Hisseli",
             "hisseli tapulu": "Hisseli"}
TR_THOUSANDS = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")


def to_num(series, money=False):
    def conv(v):
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return np.nan
        if isinstance(v, (int, float, np.number)):
            return float(v)
        s = str(v).strip().replace(" ", "").replace("TL", "").replace("₺", "")
        if money and TR_THOUSANDS.match(s):
            s = s.replace(".", "")
        if s.count(".") > 1:
            s = s.replace(".", "")
        s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return np.nan
    return series.map(conv)


def parse_upload(name: str, content: bytes):
    if name.lower().endswith((".geojson", ".json")):
        gj = json.loads(content.decode("utf-8-sig"))
        rows = []
        for i, f in enumerate(gj.get("features", [])):
            g = f.get("geometry") or {}
            if g.get("type") != "Point":
                raise ValueError(f"Özellik {i + 1}: geometri Point olmalı.")
            rows.append({**(f.get("properties") or {}), "lon": g["coordinates"][0], "lat": g["coordinates"][1]})
        return pd.DataFrame(rows)
    if not name.lower().endswith(".csv"):
        raise ValueError("Yalnızca .csv veya .geojson dosyası yüklenebilir.")
    for enc in ("utf-8-sig", "cp1254"):
        try:
            return pd.read_csv(io.BytesIO(content), sep=None, engine="python", encoding=enc, dtype=str)
        except UnicodeDecodeError:
            continue
    raise ValueError("Dosya kodlaması okunamadı (UTF-8 önerilir).")


def validate_upload(df: pd.DataFrame):
    errors, warnings = [], []
    df.columns = [ALIASES.get(c.strip().lower(), c.strip().lower()) for c in df.columns]
    pii = [c for c in df.columns if any(p == c or c.startswith(p + "_") for p in PII)]
    if pii:
        df = df.drop(columns=pii)
        warnings.append(f"Kişisel veri içeren sütunlar kaldırıldı: {', '.join(pii)}")
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return None, [f"Eksik zorunlu sütun(lar): {', '.join(missing)}"], warnings
    if len(df) == 0:
        return None, ["Dosyada veri satırı yok."], warnings
    for c in ["lat", "lon", "emsal", "gabari"]:
        df[c] = to_num(df[c])
    raw_imar = df["imar"].fillna("").astype(str).str.strip()
    raw_tapu = df["tapu"].fillna("").astype(str).str.strip()
    for c in ["fiyat_tl", "alan_m2"]:
        df[c] = to_num(df[c], money=True)
    df["imar"] = raw_imar.str.lower().map(IMAR_NORM)
    df["tapu"] = raw_tapu.str.lower().map(TAPU_NORM)
    df["ilan_tarihi"] = pd.to_datetime(df["ilan_tarihi"], errors="coerce", dayfirst=True)
    for i, r in df.iterrows():
        row = i + 2
        if any(pd.isna(r[c]) for c in ["lat", "lon", "fiyat_tl", "alan_m2"]):
            errors.append(f"Satır {row}: lat, lon, fiyat_tl veya alan_m2 boş ya da sayı değil.")
            continue
        if not G.in_study_area([r["lat"]], [r["lon"]])[0]:
            hint = " (lat/lon yer değiştirmiş olabilir)" if G.in_study_area([r["lon"]], [r["lat"]])[0] else ""
            errors.append(f"Satır {row}: koordinat ({r['lat']}, {r['lon']}) Çankaya çalışma alanı dışında{hint}.")
        if r["fiyat_tl"] <= 0 or r["alan_m2"] <= 0:
            errors.append(f"Satır {row}: fiyat ve alan pozitif olmalı.")
        elif not (50 <= r["fiyat_tl"] / r["alan_m2"] <= 250000):
            warnings.append(f"Satır {row}: birim fiyat ({r['fiyat_tl'] / r['alan_m2']:.0f} TL/m²) olağandışı.")
        if pd.notna(r["emsal"]) and not (0 <= r["emsal"] <= 5):
            errors.append(f"Satır {row}: emsal 0–5 aralığında olmalı.")
        if pd.isna(r["imar"]) and raw_imar[i] != "":
            errors.append(f"Satır {row}: imar değeri tanınmadı ({', '.join(G.IMAR)} kullanın ya da boş bırakın).")
        if pd.isna(r["tapu"]) and raw_tapu[i] != "":
            errors.append(f"Satır {row}: tapu değeri tanınmadı (Müstakil / Hisseli ya da boş).")
        if pd.isna(r["ilan_tarihi"]):
            errors.append(f"Satır {row}: ilan_tarihi okunamadı (YYYY-AA-GG).")
    if not errors and G.in_lake(df["lat"].values, df["lon"].values).any():
        warnings.append(f"{int(G.in_lake(df['lat'].values, df['lon'].values).sum())} nokta su yüzeyi üzerinde görünüyor; konumları kontrol edin.")
    dup = df.duplicated(subset=["lat", "lon", "fiyat_tl", "alan_m2"]).sum()
    if dup:
        warnings.append(f"{int(dup)} yinelenen satır bulundu ve kaldırılacak.")
    if errors:
        return None, errors, warnings
    df = df.drop_duplicates(subset=["lat", "lon", "fiyat_tl", "alan_m2"]).copy()
    df["ilan_tarihi"] = df["ilan_tarihi"].dt.strftime("%Y-%m-%d")
    df["imar"] = df["imar"].fillna("")
    df["tapu"] = df["tapu"].fillna("")
    for c in OPTIONAL_TEXT:
        if c not in df.columns:
            df[c] = ""
        df[c] = df[c].fillna("").astype(str)
    for c in ["ada", "parsel"]:
        df[c] = to_num(df[c]) if c in df.columns else np.nan
    df["kaynak"] = "yuklenen"
    df["id"] = [str(uuid.uuid4()) for _ in range(len(df))]
    return df[LISTING_COLS], errors, warnings


@api.post("/upload")
async def upload(file: UploadFile = File(...), mode: str = Form("replace")):
    content = await file.read()
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(413, "Dosya 15 MB sınırını aşıyor.")
    try:
        raw = parse_upload(file.filename or "", content)
    except Exception as exc:
        return {"ok": False, "errors": [f"Dosya okunamadı: {exc}"], "warnings": []}
    df, errors, warnings = validate_upload(raw)
    if df is None:
        return {"ok": False, "errors": errors[:30], "n_errors": len(errors), "warnings": warnings[:20]}
    if mode == "replace":
        await db.listings.delete_many({})
    elif mode == "append_uploaded":
        await db.listings.delete_many({"kaynak": "saha"})
    await db.listings.insert_many(records(df))
    total = await db.listings.count_documents({})
    if len(df) < 300:
        warnings.append(f"Ödev en az 300 ilan gerektiriyor; şu an {len(df)} ilan yüklendi.")
    return {"ok": True, "inserted": int(len(df)), "total": total, "warnings": warnings[:20], "errors": []}


@api.post("/dataset/reset-original")
async def reset_original():
    await seed_field_data(replace=True)
    return {"ok": True, "total": await db.listings.count_documents({})}


@api.post("/retrain")
async def retrain():
    if STATE["status"]["running"]:
        raise HTTPException(409, "Eğitim zaten devam ediyor.")
    STATE["status"]["running"] = True
    asyncio.create_task(run_training())
    return {"ok": True, "status": STATE["status"]}


@api.get("/retrain/status")
async def retrain_status():
    return STATE["status"]


# ---------- downloads ----------
TEMPLATE = ("ilan_no,url,lat,lon,mahalle,fiyat_tl,alan_m2,imar,emsal,gabari,tapu,kimden,ilan_tarihi\n"
            "1300000001,https://www.sahibinden.com/ilan/1300000001/detay,39.8629,32.6503,Yaşamkent,18500000,620,Konut,0.60,9.50,Müstakil,Emlak Ofisinden,2026-12-05\n"
            "1300000002,https://www.sahibinden.com/ilan/1300000002/detay,39.8229,32.9523,Yakupabdal,2400000,1050,Tarla,,,Hisseli,Sahibinden,2026-12-08\n")


def data_dictionary(e: ml.Engine):
    c = e.report["cleaning"]
    lines = ["# Veri Sözlüğü – Çankaya (Ankara) Arsa Değerleme", "",
             f"Model sürümü: v{e.version} · En iyi model: {e.report['best_model']} · Eğitim tarihi: {e.report['trained_at'][:10]}", "",
             f"İlan sayısı: {c['ham_ilan']} (arsa olmayan ve 50 m² altı {c['arsa_olmayan_cikarilan']}, aykırı değer {c['aykiri_deger_cikarilan']} "
             f"çıkarıldı; modelde {c['egitimde_kullanilan']} ilan).", "",
             "Hedef değişken: `unit_tl_m2` = fiyat_tl / alan_m2 (TL/m²). Modeller log(TL/m²) üzerinde eğitilir.", "",
             "Koordinatlar: WGS84 (EPSG:4326) `latitude`, `longitude`; projeksiyonlu `x`, `y` UTM Zone 36N (EPSG:32636), metre.", "",
             "## İlan alanları", "", "| Alan | Açıklama | Birim |", "|---|---|---|",
             "| ilan_no | İlan numarası (yalnızca regression_dataset.csv, rapor eki için) | - |",
             "| ilan_tarihi | İlanın yayın tarihi | YYYY-AA-GG |", "| mahalle | Mahalle adı | - |",
             "| fiyat_tl | İlan fiyatı | TL |", "| alan_m2 | Parsel alanı | m² |",
             "| imar | Konut, Villa, Ticari, Ticari+Konut, Sanayi, Tarla, Belirtilmemiş | - |",
             "| emsal | Emsal / KAKS (ilanda yazmıyorsa boş) | oran |", "| gabari | Maks. bina yüksekliği (ilanda yazmıyorsa boş) | m |",
             "| tapu | Müstakil / Hisseli / Belirtilmemiş | - |", "| kimden | Sahibinden / Emlak Ofisinden / İnşaat Firmasından | - |",
             "| doldurulan_alanlar | İlanda yazmadığı için kural tabanlı doldurulan alanlar (imar: mahalle modu, emsal: mahalle/imar medyanı, gabari: emsalden, tapu: Müstakil) | - |",
             "", "Konum: ilanlar kendi mahalle sınırı içinde, imar türüne uygun (yapılaşma oranına göre ağırlıklı) bir 100 m hücreye yerleştirilmiştir.", "",
             "## Model öznitelikleri", "", "| Öznitelik | Açıklama | Birim | Kaynak | Çözünürlük | Tarih |", "|---|---|---|---|---|---|"]
    lines += [f"| {k} | {v[0]} | {v[1]} | {v[2]} | {v[3]} | {v[4]} |" for k, v in G.FEATURE_INFO.items()]
    lines += ["", "## Çıktı alanları", "", "| Alan | Açıklama |", "|---|---|", "| pred_m2 | Model tahmini birim değer (TL/m²) |",
              "| oof_m2 | Mekânsal blok CV dışı-katman tahmini (TL/m²) |", "| index | Fiyat endeksi (çalışma alanı medyanı = 100) |",
              "| ratio | unit_tl_m2 / pred_m2 |", "| label | Ucuz (<0,85), Makul (0,85–1,15), Pahalı (>1,15) |", "",
              "Değer haritası 100 m düzenli ızgarada, 1.000 m² konut imarlı referans parsel (emsal 0,60, gabari 9,5 m) için üretilmiştir."]
    return "\n".join(lines)


def attach(body, media, filename):
    return Response(body, media_type=media, headers={"Content-Disposition": f"attachment; filename={filename}"})


def point_table(e: ml.Engine):
    from pyproj import Transformer
    d = listing_view(e)
    X = G.build_features(d)
    x, y = Transformer.from_crs("EPSG:4326", "EPSG:32636", always_xy=True).transform(d["lon"].values, d["lat"].values)
    base = pd.DataFrame({"ilan_no": d["ilan_no"], "ilan_tarihi": d["ilan_tarihi"], "latitude": d["lat"], "longitude": d["lon"],
                         "x": np.round(x, 1), "y": np.round(y, 1), "mahalle": d["mahalle"], "fiyat_tl": d["fiyat_tl"],
                         "imar": d["imar"], "tapu": d["tapu"], "kimden": d["kimden"], "unit_tl_m2": d["fiyat_m2"].round(2),
                         "doldurulan_alanlar": d["doldurulan"].fillna("") if "doldurulan" in d else ""})
    out = pd.concat([base, X.round(5)], axis=1)
    preds = d[["pred_m2", "oof_m2", "index", "ratio", "label"]].round(3)
    return out, preds


@api.get("/download/{name}")
async def download(name: str):
    if name == "template.csv":
        return attach(TEMPLATE.encode("utf-8-sig"), "text/csv", "ilan_sablonu.csv")
    e = eng()
    if name == "data_dictionary.md":
        return attach(data_dictionary(e).encode("utf-8"), "text/markdown", "data_dictionary.md")
    if name == "model_report.json":
        return attach(json.dumps(e.report, ensure_ascii=False, indent=1).encode("utf-8"), "application/json", f"model_raporu_v{e.version}.json")
    table, preds = point_table(e)
    if name == "regression_dataset.csv":
        return attach(table.drop(columns=["fiyat_tl", "kimden"]).to_csv(index=False).encode("utf-8-sig"), "text/csv", "regression_dataset.csv")
    pub = pd.concat([table.drop(columns=["ilan_no"]), preds], axis=1)
    if name == "valuation_results.csv":
        cols = ["latitude", "longitude", "mahalle", "imar", "fiyat_tl", "unit_tl_m2", "pred_m2", "oof_m2", "index", "ratio", "label", "ilan_tarihi"]
        return attach(pub[cols].to_csv(index=False).encode("utf-8-sig"), "text/csv", f"degerleme_sonuclari_v{e.version}.csv")
    if name == "value_points.csv":
        return attach(pub.to_csv(index=False).encode("utf-8-sig"), "text/csv", "value_points.csv")
    if name in ("value_points.geojson", "value_points.gpkg"):
        import geopandas as gpd
        gdf = gpd.GeoDataFrame(pub, geometry=gpd.points_from_xy(pub["longitude"], pub["latitude"]), crs="EPSG:4326")
        if name.endswith(".geojson"):
            return attach(gdf.to_json(na="null"), "application/geo+json", "value_points.geojson")
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "value_points.gpkg"
            gdf.to_file(path, layer="value_points", driver="GPKG")
            return attach(path.read_bytes(), "application/geopackage+sqlite3", "value_points.gpkg")
    raise HTTPException(404, "Dosya bulunamadı")


app.include_router(api)
app.add_middleware(CORSMiddleware, allow_credentials=True, allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
                   allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
async def startup():
    app.state.boot = asyncio.create_task(bootstrap())


@app.on_event("shutdown")
async def shutdown():
    app.state.boot.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.boot
    client.close()
