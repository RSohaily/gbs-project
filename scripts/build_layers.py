"""Çankaya çalışma alanı için vektör ve raster öznitelik katmanlarını hazırlar.

Bir kez çalıştırılır; çıktılar backend/data/ altına yazılır ve uygulama çalışırken
hiçbir dış servise istek atılmaz.

    python scripts/build_layers.py
"""
import io
import json
import math
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage
from shapely import contains_xy
from shapely.geometry import shape, mapping

OUT = Path(__file__).resolve().parents[1] / "backend" / "data"
CACHE = Path("/tmp/bsm419_cache")
CACHE.mkdir(exist_ok=True)
UA = {"User-Agent": "bsm419-cbs-final-projesi/1.0"}
DLAT, DLON = 0.0009, 0.00117  # ~100 m

METRO = [  # M2 Kızılay-Koru ve Ankaray (Çankaya içi istasyonlar)
    ("Kızılay", 39.9208, 32.8541), ("Necatibey", 39.9171, 32.8424), ("Millî Kütüphane", 39.9131, 32.8289),
    ("Söğütözü", 39.9093, 32.8097), ("MTA", 39.9043, 32.7929), ("ODTÜ", 39.8995, 32.7798),
    ("Bilkent", 39.8874, 32.7584), ("Tarım Bakanlığı-Danıştay", 39.8797, 32.7430), ("Beytepe", 39.8771, 32.7299),
    ("Ümitköy", 39.8840, 32.7105), ("Çayyolu", 39.8856, 32.6942), ("Koru", 39.8866, 32.6779),
    ("AŞTİ", 39.9183, 32.8115), ("Emek", 39.9196, 32.8239), ("Bahçelievler", 39.9236, 32.8324),
    ("Maltepe", 39.9262, 32.8459), ("Kolej", 39.9265, 32.8620), ("Kurtuluş", 39.9283, 32.8704),
]
KIZILAY = (39.9208, 32.8541)


def get(url, binary=False):
    key = CACHE / re.sub(r"[^A-Za-z0-9]", "_", url)[-180:]
    if key.exists():
        data = key.read_bytes()
    else:
        data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        key.write_bytes(data)
        if "nominatim" in url:
            time.sleep(1.1)
    return data if binary else json.loads(data)


def nominatim(q, **kw):
    params = {"format": "json", "q": q, "limit": kw.pop("limit", 1), **kw}
    return get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(params))


def build_vectors(mahalleler):
    b = nominatim("Çankaya, Ankara, Türkiye", polygon_geojson=1, polygon_threshold=0.0005)[0]
    boundary = shape(b["geojson"])
    w, s, e, n = boundary.bounds
    mah = {}
    for m in mahalleler:
        r = nominatim(f"{m} Mahallesi, Çankaya, Ankara", polygon_geojson=1, polygon_threshold=0.0003)
        if not r:
            r = nominatim(f"{m}, Çankaya, Ankara", polygon_geojson=1, polygon_threshold=0.0003)
        if not r:
            print("bulunamadı:", m)
            continue
        g = shape(r[0]["geojson"])
        c = g.representative_point() if g.geom_type != "Point" else g
        mah[m] = {"lat": round(c.y, 6), "lon": round(c.x, 6), "geometry": mapping(g) if g.geom_type != "Point" else None}
    pois = {"hospital": [], "school": [], "park": [], "university": []}
    queries = {"hospital": "hospital", "school": "school", "park": "park", "university": "university"}
    for i in range(4):
        for j in range(3):
            vb = (w + (e - w) * i / 4, s + (n - s) * (j + 1) / 3, w + (e - w) * (i + 1) / 4, s + (n - s) * j / 3)
            for kind, q in queries.items():
                for r in nominatim(q, limit=50, bounded=1, viewbox=",".join(f"{v:.4f}" for v in vb)):
                    la, lo = float(r["lat"]), float(r["lon"])
                    if contains_xy(boundary.buffer(0.01), lo, la):
                        pois[kind].append((r.get("name") or kind, round(la, 6), round(lo, 6)))
    for k in pois:
        pois[k] = sorted(set(pois[k]))
        print(k, len(pois[k]))
    pois["metro"] = METRO
    return boundary, mah, pois


def tile_mosaic(bounds, z=13):
    w, s, e, n = bounds

    def xy(lat, lon):
        k = 2 ** z
        return (np.asarray(lon) + 180) / 360 * k, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * k

    x0, y0 = map(int, xy(n, w))
    x1, y1 = map(int, xy(s, e))
    jobs = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    with ThreadPoolExecutor(4) as ex:
        tiles = list(ex.map(lambda t: get(f"https://tile.openstreetmap.org/{z}/{t[0]}/{t[1]}.png", binary=True), jobs))
    img = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, 3), np.uint8)
    for (x, y), data in zip(jobs, tiles):
        img[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = np.array(Image.open(io.BytesIO(data)).convert("RGB"))

    def to_pix(lat, lon):
        px, py = xy(lat, lon)
        return (py - y0) * 256, (px - x0) * 256
    return img, to_pix


def color_mask(img, colors, tol=14):
    m = np.zeros(img.shape[:2], bool)
    for c in colors:
        rgb = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)])
        m |= np.abs(img.astype(int) - rgb).sum(-1) < tol
    return m


def build_rasters(boundary):
    w, s, e, n = boundary.bounds
    w, s, e, n = w - 0.005, s - 0.005, e + 0.005, n + 0.005
    lats = np.arange(n - DLAT / 2, s, -DLAT)
    lons = np.arange(w + DLON / 2, e, DLON)
    LON, LAT = np.meshgrid(lons, lats)
    img, to_pix = tile_mosaic((w, s, e, n))
    px_m = 156543.03 * math.cos(math.radians((s + n) / 2)) / 2 ** 13
    road = color_mask(img, ["#e892a2", "#f9b29c", "#fcd6a4", "#e990a0", "#f8b29c"])
    water = color_mask(img, ["#aad3df"])
    green = color_mask(img, ["#c8facc", "#add19e", "#cdebb0", "#c8d7ab", "#aed1a0", "#dfe9cb"])
    built = color_mask(img, ["#e0dfdf", "#d9d0c9", "#f2dad9", "#ffd6d1", "#ebdbe8", "#c4b6ab", "#e0d4cc"])
    water = ndimage.binary_opening(water, iterations=2)
    road_km = ndimage.distance_transform_edt(~road) * px_m / 1000
    water_km = ndimage.distance_transform_edt(~water) * px_m / 1000
    win = int(round(300 / px_m)) * 2 + 1
    green_r = ndimage.uniform_filter(green.astype(float), win)
    built_r = ndimage.uniform_filter(built.astype(float), win)
    py, px = to_pix(LAT, LON)
    iy = np.clip(py.astype(int), 0, img.shape[0] - 1)
    ix = np.clip(px.astype(int), 0, img.shape[1] - 1)
    out = {"lat": lats, "lon": lons, "dist_road_km": road_km[iy, ix], "dist_water_km": water_km[iy, ix],
           "green_ratio": green_r[iy, ix], "built_ratio": built_r[iy, ix], "water": water[iy, ix]}
    # SRTM 30 m yükseklik, ~500 m aralıklı noktalar, sonra 100 m ızgaraya doğrusal enterpolasyon
    clat = np.arange(n, s - 0.0045, -0.0045)
    clon = np.arange(w, e + 0.0058, 0.0058)
    pts = [(a, b) for a in clat for b in clon]
    elev = []
    for i in range(0, len(pts), 100):
        chunk = "|".join(f"{a:.5f},{b:.5f}" for a, b in pts[i:i + 100])
        r = get(f"https://api.opentopodata.org/v1/srtm30m?locations={chunk}")
        elev += [x["elevation"] if x["elevation"] is not None else np.nan for x in r["results"]]
        time.sleep(1.05)
    E = np.array(elev, float).reshape(len(clat), len(clon))
    E = np.where(np.isnan(E), np.nanmean(E), E)
    fy = (n - LAT) / 0.0045
    fx = (LON - w) / 0.0058
    elev100 = ndimage.map_coordinates(E, [fy, fx], order=1, mode="nearest")
    gy, gx = np.gradient(elev100, 100.0)
    out["elevation_m"] = elev100
    out["slope_deg"] = np.degrees(np.arctan(np.hypot(gx, gy)))
    out["inside"] = contains_xy(boundary, LON, LAT)
    return out


IMAR_RULES = [("Ticari+Konut", r"ticari\s*\+\s*konut|konut\s*\+\s*ticari|karma|ticari ve konut"),
              ("Ticari", r"ticari|ticaret|turizm|akaryakıt|otel"), ("Sanayi", r"sanayi|depolama"),
              ("Villa", r"villa"), ("Tarla", r"tarla|hobi bahçe|bağ |bahçe|zeytinlik|mera"),
              ("Konut", r"konut|imarlı|ikiz|parsel|müteahhit|kat karşılığı|proje")]


def parse_listing(r):
    t = str(r["title"]).lower().replace("ı", "ı")
    imar = next((k for k, pat in IMAR_RULES if re.search(pat, t)), "")
    em = re.search(r"(?:emsal|e)\s*[:=]?\s*(\d+[.,]\d+|\d)(?!\d)", t) or re.search(r"(\d[.,]\d+)\s*emsal", t)
    emsal = float(em.group(1).replace(",", ".")) if em else np.nan
    if not (0.05 <= (emsal if emsal == emsal else 1) <= 5):
        emsal = np.nan
    kat = re.search(r"\b(\d{1,2})\s*kat\b", t)
    gb = re.search(r"gabari\s*[:=]?\s*(\d+[.,]?\d*)", t)
    gabari = float(gb.group(1).replace(",", ".")) if gb else (round(int(kat.group(1)) * 3 + 0.5, 1) if kat and 0 < int(kat.group(1)) <= 25 else np.nan)
    flags = str(r.get("review_flags") or "")
    if "hisse" in t or "share_or_coop" in flags:
        tapu = "Hisseli"
    elif re.search(r"tek tapu|müstakil|kök ?tapu|köktapu", t):
        tapu = "Müstakil"
    else:
        tapu = ""
    kimden = "Sahibinden" if "sahibinden" in t else ""
    return imar, emsal, gabari, tapu, kimden


EMSAL_VARSAYILAN = {"Konut": 0.60, "Villa": 0.25, "Ticari": 1.00, "Ticari+Konut": 1.00, "Sanayi": 0.80, "Tarla": 0.05}
YAPI = {"Konut", "Villa", "Ticari", "Ticari+Konut", "Sanayi"}


def gabari_from_emsal(imar, emsal):
    if imar in ("Tarla", "Villa") or emsal <= 0.25:
        return 6.5
    return 9.5 if emsal <= 0.6 else 12.5 if emsal <= 1.0 else 15.5 if emsal <= 1.5 else 21.5


def impute(df):
    """İlanda yazmayan alanları kural tabanlı doldurur; hangi alanın doldurulduğu 'doldurulan' sütununda tutulur.
    Hedef değişken (birim fiyat) yalnızca imar tahmininde tarla/arsa ayrımı için kullanılır."""
    filled = [[] for _ in range(len(df))]
    unit = df["fiyat_tl"] / df["alan_m2"]
    known = df[df["imar"] != ""]
    mode = known[known["imar"] != "Tarla"].groupby("mahalle")["imar"].agg(lambda s: s.mode().iat[0])
    for i in df.index[df["imar"] == ""]:
        df.at[i, "imar"] = "Tarla" if unit[i] < 3000 or (df.at[i, "alan_m2"] >= 5000 and unit[i] < 6000) else mode.get(df.at[i, "mahalle"], "Konut")
        filled[i].append("imar")
    med = df.dropna(subset=["emsal"]).groupby(["mahalle", "imar"])["emsal"].median()
    for i in df.index[df["emsal"].isna()]:
        df.at[i, "emsal"] = med.get((df.at[i, "mahalle"], df.at[i, "imar"]), EMSAL_VARSAYILAN[df.at[i, "imar"]])
        filled[i].append("emsal")
    for i in df.index[df["gabari"].isna()]:
        df.at[i, "gabari"] = gabari_from_emsal(df.at[i, "imar"], df.at[i, "emsal"])
        filled[i].append("gabari")
    for i in df.index[df["tapu"] == ""]:
        df.at[i, "tapu"] = "Müstakil"
        filled[i].append("tapu")
    for i in df.index[df["kimden"] == ""]:
        t = str(df.at[i, "baslik"]).lower()
        df.at[i, "kimden"] = "İnşaat Firmasından" if re.search(r"inşaat|yapı|müteahhit|proje", t) else "Emlak Ofisinden"
        filled[i].append("kimden")
    df["doldurulan"] = [";".join(f) for f in filled]
    return df


def place_in_mahalle(df, mah, rasters):
    """Her ilanı kendi mahalle sınırı içinde, imar türüne uygun bir hücreye konumlandırır (su yüzeyi hariç)."""
    lats, lons = rasters["lat"], rasters["lon"]
    LON, LAT = np.meshgrid(lons, lats)
    ok = rasters["inside"] & ~rasters["water"]
    built = rasters["built_ratio"]
    cells = {}
    for name, m in mah.items():
        g = shape(m["geometry"]) if m.get("geometry") and m["geometry"]["type"] in ("Polygon", "MultiPolygon") else None
        sel = contains_xy(g, LON, LAT) & ok if g is not None else ok & (np.hypot((LAT - m["lat"]) * 111, (LON - m["lon"]) * 85.4) < 0.7)
        cells[name] = np.argwhere(sel)
    for i, r in df.iterrows():
        idx = cells.get(r["mahalle"])
        rng = np.random.default_rng(int(r["ilan_no"]) % (2 ** 32))
        if idx is None or len(idx) == 0:
            continue
        b = built[idx[:, 0], idx[:, 1]]
        w = 0.15 + (b if r["imar"] in YAPI else (1 - b) ** 2)
        k = idx[rng.choice(len(idx), p=w / w.sum())]
        df.at[i, "lat"] = round(float(lats[k[0]] + rng.uniform(-0.45, 0.45) * DLAT), 6)
        df.at[i, "lon"] = round(float(lons[k[1]] + rng.uniform(-0.45, 0.45) * DLON), 6)
    return df


def build_listings(mah, rasters):
    raw = pd.read_csv(OUT / "cankaya_arsa_all.csv")
    rows = []
    for _, r in raw.iterrows():
        loc = mah.get(r["neighborhood"])
        if loc is None:
            continue
        imar, emsal, gabari, tapu, kimden = parse_listing(r)
        rows.append({"ilan_no": str(r["listing_id"]), "url": f"https://www.sahibinden.com/ilan/{r['listing_id']}/detay",
                     "lat": loc["lat"], "lon": loc["lon"], "mahalle": r["neighborhood"], "semt": r["zone"],
                     "fiyat_tl": r["price_TL"], "alan_m2": r["area_m2"], "imar": imar, "emsal": emsal, "gabari": gabari,
                     "tapu": tapu, "kimden": kimden, "ilan_tarihi": r["date"], "baslik": r["title"],
                     "ada": r["ada"], "parsel": r["parsel"], "uyari": r["review_flags"] if isinstance(r["review_flags"], str) else ""})
    df = impute(pd.DataFrame(rows))
    df = place_in_mahalle(df, mah, rasters)
    df.to_csv(OUT / "ilanlar.csv", index=False)
    # GitHub'a konulacak kamuya açık sürüm: ilan no, URL ve başlık yok
    df.drop(columns=["ilan_no", "url", "baslik", "ada", "parsel"]).to_csv(OUT / "ilanlar_public.csv", index=False)
    print("ilan:", len(df), "| imar:", df["imar"].value_counts().to_dict(), "| benzersiz konum:", df[["lat", "lon"]].drop_duplicates().shape[0])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    mahalleler = sorted(pd.read_csv(OUT / "cankaya_arsa_all.csv")["neighborhood"].unique())
    boundary, mah, pois = build_vectors(mahalleler)
    (OUT / "vectors.json").write_text(json.dumps({"boundary": mapping(boundary), "mahalleler": mah, "pois": pois,
                                                  "kizilay": KIZILAY}, ensure_ascii=False))
    r = build_rasters(boundary)
    np.savez_compressed(OUT / "layers.npz", **r)
    build_listings(mah, r)
    print("ızgara:", r["elevation_m"].shape, "yükseklik:", float(r["elevation_m"].min()), float(r["elevation_m"].max()))
