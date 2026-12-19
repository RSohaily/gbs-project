"""Uzaktan algılama katmanları: Sentinel-2 L2A (NDVI, NDBI, MNDWI, RGB) ve ESA WorldCover (arazi örtüsü, yapılaşma).

Görüntüler herkese açık bulut-optimize GeoTIFF arşivlerinden (Element84 Earth Search STAC, ESA WorldCover S3)
okunur, uygulamanın 100 m ızgarasına yeniden örneklenir ve backend/data altına yazılır.

    python scripts/build_rs_layers.py
"""
import json
from pathlib import Path

import numpy as np
import rasterio
import requests
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

OUT = Path(__file__).resolve().parents[1] / "backend" / "data"
STAC = "https://earth-search.aws.element84.com/v1/search"
DATE = "2026-09-12"
WC = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/{v}/{y}/map/ESA_WorldCover_10m_{y}_{v}_{t}_Map.tif"
DLAT, DLON = 0.0009, 0.00117


def scenes(bbox):
    body = {"collections": ["sentinel-2-l2a"], "bbox": bbox, "datetime": f"{DATE}T00:00:00Z/{DATE}T23:59:59Z", "limit": 20}
    feats = requests.post(STAC, json=body, timeout=60).json()["features"]
    best = {}
    for f in feats:  # her MGRS karesi için en az bulutlu sahne
        tile = f["properties"]["grid:code"]
        if tile not in best or f["properties"]["eo:cloud_cover"] < best[tile]["properties"]["eo:cloud_cover"]:
            best[tile] = f
    return list(best.values())


def mosaic(urls, shape, transform, resampling, dtype="float32", nodata=0):
    dst = np.zeros(shape, dtype)
    for url in urls:
        with rasterio.open(url) as src, WarpedVRT(src, crs="EPSG:4326", transform=transform, width=shape[1], height=shape[0],
                                                  resampling=resampling, src_nodata=nodata, nodata=0) as vrt:
            tmp = vrt.read(1).astype(dtype)
        dst = np.where(dst == 0, tmp, dst)
    return dst


def main():
    L = dict(np.load(OUT / "layers.npz"))
    north, west = L["lat"][0] + DLAT / 2, L["lon"][0] - DLON / 2
    shape = (len(L["lat"]), len(L["lon"]))
    south, east = north - shape[0] * DLAT, west + shape[1] * DLON
    grid_tf = from_origin(west, north, DLON, DLAT)
    items = scenes([west, south, east, north])
    print("sahneler:", [i["id"] for i in items])
    band = lambda key: [i["assets"][key]["href"] for i in items]

    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", AWS_NO_SIGN_REQUEST="YES"):
        b = {k: mosaic(band(k), shape, grid_tf, Resampling.average) for k in ["green", "red", "nir", "swir16"]}
        nd = lambda a, c: np.where((a + c) > 0, (a - c) / np.maximum(a + c, 1), 0)
        L["ndvi"] = nd(b["nir"], b["red"]).astype("float32")
        L["ndbi"] = nd(b["swir16"], b["nir"]).astype("float32")
        L["mndwi"] = nd(b["green"], b["swir16"]).astype("float32")

        wc = {}
        for v, y in [("v100", 2020), ("v200", 2021)]:
            urls = [WC.format(v=v, y=y, t=t) for t in ["N39E030", "N39E033"]]
            cls = mosaic(urls, shape, grid_tf, Resampling.mode, dtype="uint8")
            fine_tf = from_origin(west, north, DLON / 5, DLAT / 5)
            fine = mosaic(urls, (shape[0] * 5, shape[1] * 5), fine_tf, Resampling.nearest, dtype="uint8")
            frac = (fine == 50).reshape(shape[0], 5, shape[1], 5).mean(axis=(1, 3)).astype("float32")
            wc[y] = (cls, frac)
        L["landcover"] = wc[2021][0]
        L["wc_built_pct"] = wc[2021][1]
        L["built_change"] = (wc[2021][1] - wc[2020][1]).astype("float32")

        # RGB görüntü (~20 m) – Uydu Görüntüsü sayfası için
        step = 0.0002
        rgb_shape = (int((north - south) / step), int((east - west) / step))
        rgb_tf = from_origin(west, north, step, step)
        rgb = np.stack([mosaic(band(k), rgb_shape, rgb_tf, Resampling.average) for k in ["red", "green", "blue"]], -1)
    img = np.clip(rgb / 3000 * 255, 0, 255).astype("uint8")
    Image.fromarray(img).save(OUT / "sentinel2_rgb.jpg", quality=82)
    meta = {"date": DATE, "scenes": [i["id"] for i in items], "cloud_cover": [i["properties"]["eo:cloud_cover"] for i in items],
            "bands": "B4 (kırmızı), B3 (yeşil), B2 (mavi)", "product": "Sentinel-2 L2A (yüzey yansıtımı)",
            "bounds": {"north": north, "south": south, "west": west, "east": east}, "resolution_m": 20}
    (OUT / "sentinel2_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    np.savez_compressed(OUT / "layers.npz", **L)
    ins = L["inside"]
    for k in ["ndvi", "ndbi", "mndwi", "wc_built_pct", "built_change"]:
        print(k, np.round(np.percentile(L[k][ins], [1, 50, 99]), 3))
    print("arazi örtüsü sınıfları:", np.unique(L["landcover"][ins], return_counts=True))


if __name__ == "__main__":
    main()
