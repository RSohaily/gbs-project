"""Çankaya (Ankara) çalışma alanı: vektör/raster katmanlar ve öznitelik hesaplama.

Katmanlar scripts/build_layers.py ile bir kez üretilir ve data/ klasöründen okunur.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely import contains_xy
from shapely.geometry import shape

DATA = Path(__file__).parent / "data"
VEC = json.loads((DATA / "vectors.json").read_text())
_L = np.load(DATA / "layers.npz")
RASTER = {k: _L[k] for k in _L.files}

LATS, LONS = RASTER["lat"], RASTER["lon"]
GRID_DLAT, GRID_DLON = 0.0009, 0.00117
BBOX = {"north": float(LATS[0] + GRID_DLAT / 2), "south": float(LATS[-1] - GRID_DLAT / 2),
        "west": float(LONS[0] - GRID_DLON / 2), "east": float(LONS[-1] + GRID_DLON / 2)}
BOUNDARY = shape(VEC["boundary"])
CENTER = {"lat": 39.815, "lng": 32.86}
LAT0, LON0 = 39.88, 32.80
KX, KY = 85.4, 111.0
KIZILAY = tuple(VEC["kizilay"])
MAHALLELER = VEC["mahalleler"]
POIS = VEC["pois"]

IMAR = {"Konut": 0, "Villa": 1, "Ticari": 2, "Ticari+Konut": 3, "Sanayi": 4, "Tarla": 5, "Belirtilmemiş": 6}
TAPU = {"Müstakil": 0, "Hisseli": 1, "Belirtilmemiş": 2}
KIMDEN = ["Sahibinden", "Emlak Ofisinden", "İnşaat Firmasından"]
DEFAULT_PARCEL = {"alan_m2": 1000.0, "imar": "Konut", "emsal": 0.60, "gabari": 9.5, "tapu": "Müstakil"}

RASTER_FEATURES = ["dist_road_km", "dist_water_km", "elevation_m", "slope_deg", "green_ratio", "built_ratio",
                   "ndvi", "ndbi", "mndwi", "landcover", "wc_built_pct", "built_change"]
FEATURES = ["alan_m2", "emsal", "gabari", "imar_kod", "tapu_kod", "dist_kizilay_km", "dist_metro_km", "dist_road_km",
            "dist_school_km", "dist_hospital_km", "dist_university_km", "dist_park_km", "dist_water_km",
            "elevation_m", "slope_deg", "green_ratio", "built_ratio", "ndvi", "ndbi", "mndwi", "landcover",
            "wc_built_pct", "built_change"]
S2_META = json.loads((DATA / "sentinel2_meta.json").read_text())
FEATURE_INFO = {
    "alan_m2": ("Parsel alanı", "m²", "İlan", "-", "Aralık 2026"),
    "emsal": ("Emsal (KAKS); ilanda yoksa boş", "oran", "İlan başlığı/açıklaması", "-", "Aralık 2026"),
    "gabari": ("Gabari (maks. yükseklik); ilanda yoksa boş", "m", "İlan başlığı/açıklaması", "-", "Aralık 2026"),
    "imar_kod": ("İmar durumu (0 Konut, 1 Villa, 2 Ticari, 3 Ticari+Konut, 4 Sanayi, 5 Tarla, 6 Belirtilmemiş)", "kod", "İlan", "-", "Aralık 2026"),
    "tapu_kod": ("Tapu durumu (0 Müstakil, 1 Hisseli, 2 Belirtilmemiş)", "kod", "İlan", "-", "Aralık 2026"),
    "dist_kizilay_km": ("Kent merkezine (Kızılay) uzaklık", "km", "OpenStreetMap", "nokta", "Aralık 2026"),
    "dist_metro_km": ("En yakın metro/Ankaray istasyonuna uzaklık", "km", "OpenStreetMap (M2, Ankaray)", "nokta", "Aralık 2026"),
    "dist_road_km": ("Ana yola (otoyol, ana arter, birincil yol) uzaklık", "km", "OpenStreetMap yol ağı", "~19 m", "Aralık 2026"),
    "dist_school_km": ("En yakın okula uzaklık", "km", "OpenStreetMap (amenity=school)", "nokta", "Aralık 2026"),
    "dist_hospital_km": ("En yakın hastaneye uzaklık", "km", "OpenStreetMap (amenity=hospital)", "nokta", "Aralık 2026"),
    "dist_university_km": ("En yakın üniversiteye uzaklık", "km", "OpenStreetMap (amenity=university)", "nokta", "Aralık 2026"),
    "dist_park_km": ("En yakın parka uzaklık", "km", "OpenStreetMap (leisure=park)", "nokta", "Aralık 2026"),
    "dist_water_km": ("Su yüzeyine (göl/gölet) uzaklık", "km", "OpenStreetMap su alanları", "~19 m", "Aralık 2026"),
    "elevation_m": ("Yükseklik", "m", "SRTM 1 arc-second (30 m) DEM", "30 m → 100 m", "2000 (SRTM)"),
    "slope_deg": ("Eğim (DEM'den türetildi)", "derece", "SRTM 30 m DEM", "100 m", "2000 (SRTM)"),
    "green_ratio": ("300 m çevrede yeşil alan oranı (park, orman, çayır)", "0–1", "OpenStreetMap arazi kullanımı", "~19 m", "Aralık 2026"),
    "built_ratio": ("300 m çevrede yapılaşmış alan oranı (konut, ticari, sanayi)", "0–1", "OpenStreetMap arazi kullanımı", "~19 m", "Aralık 2026"),
    "ndvi": ("NDVI = (B8−B4)/(B8+B4), 100 m hücre ortalaması", "-1..1", "Sentinel-2 L2A", "10 m → 100 m", "12.09.2026"),
    "ndbi": ("NDBI = (B11−B8)/(B11+B8), 100 m hücre ortalaması", "-1..1", "Sentinel-2 L2A", "20 m → 100 m", "12.09.2026"),
    "mndwi": ("MNDWI = (B3−B11)/(B3+B11), 100 m hücre ortalaması", "-1..1", "Sentinel-2 L2A", "20 m → 100 m", "12.09.2026"),
    "landcover": ("Arazi örtüsü sınıfı (10 ağaç, 30 çayır, 40 tarım, 50 yapay yüzey, 60 çıplak, 80 su)", "sınıf", "ESA WorldCover v200", "10 m → 100 m (mod)", "2021"),
    "wc_built_pct": ("100 m hücrede yapılaşmış alan oranı", "0–1", "ESA WorldCover v200 (sınıf 50)", "10 m → 100 m", "2021"),
    "built_change": ("Yapılaşmış alan oranı değişimi 2020→2021", "oran farkı", "ESA WorldCover v100 / v200", "10 m → 100 m", "2020–2021"),
}


def to_km(lat, lon):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def dist_points(lat, lon, pts):
    x, y = to_km(lat, lon)
    px, py = to_km(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
    best = np.full(np.shape(x), np.inf)
    for a, b in zip(px, py):
        best = np.minimum(best, np.hypot(x - a, y - b))
    return best


def _cell(lat, lon):
    i = np.clip(((BBOX["north"] - np.asarray(lat, float)) / GRID_DLAT).astype(int), 0, len(LATS) - 1)
    j = np.clip(((np.asarray(lon, float) - BBOX["west"]) / GRID_DLON).astype(int), 0, len(LONS) - 1)
    return i, j


def in_study_area(lat, lon):
    return contains_xy(BOUNDARY, np.asarray(lon, float), np.asarray(lat, float))


def in_lake(lat, lon):
    i, j = _cell(lat, lon)
    return RASTER["water"][i, j]


def _pts(kind):
    return [(p[1], p[2]) for p in POIS[kind]]


def point_features(lat, lon, extra_metro=(), extra_parks=()):
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    i, j = _cell(lat, lon)
    f = {k: RASTER[k][i, j] for k in RASTER_FEATURES}
    f.update(poi_features(lat, lon, extra_metro, extra_parks))
    return f


def poi_features(lat, lon, extra_metro=(), extra_parks=()):
    return {
        "dist_kizilay_km": dist_points(lat, lon, [KIZILAY]),
        "dist_metro_km": dist_points(lat, lon, _pts("metro") + [tuple(p) for p in extra_metro]),
        "dist_school_km": dist_points(lat, lon, _pts("school")),
        "dist_hospital_km": dist_points(lat, lon, _pts("hospital")),
        "dist_university_km": dist_points(lat, lon, _pts("university")),
        "dist_park_km": dist_points(lat, lon, _pts("park") + [tuple(p) for p in extra_parks]),
    }


def norm_cat(series, mapping):
    s = series.fillna("").astype(str).str.strip()
    return s.where(s.isin(mapping), "Belirtilmemiş")


def build_features(df, extra_metro=(), extra_parks=()):
    out = pd.DataFrame(point_features(df["lat"].values, df["lon"].values, extra_metro, extra_parks), index=df.index)
    out["alan_m2"] = pd.to_numeric(df["alan_m2"]).astype(float).values
    out["emsal"] = pd.to_numeric(df["emsal"], errors="coerce").values
    out["gabari"] = pd.to_numeric(df["gabari"], errors="coerce").values
    out["imar_kod"] = norm_cat(df["imar"], IMAR).map(IMAR).astype(int).values
    out["tapu_kod"] = norm_cat(df["tapu"], TAPU).map(TAPU).astype(int).values
    return out[FEATURES]


def grid_coords():
    LON, LAT = np.meshgrid(LONS, LATS)
    return LAT, LON


def grid_spatial():
    LAT, LON = grid_coords()
    f = {k: RASTER[k].ravel() for k in RASTER_FEATURES}
    f.update(poi_features(LAT.ravel(), LON.ravel()))
    return pd.DataFrame(f)


def load_field_listings():
    # ilanlar.csv (ilan no/URL içeren tam sürüm) yalnızca yerelde tutulur; yoksa kamuya açık sürüm kullanılır
    path = DATA / "ilanlar.csv"
    df = pd.read_csv(path if path.exists() else DATA / "ilanlar_public.csv", dtype={"ilan_no": str})
    for c in ["ilan_no", "url", "baslik", "ada", "parsel"]:
        if c not in df:
            df[c] = np.nan if c in ("ada", "parsel") else ""
    df["kaynak"] = "saha"
    return df
