# Read-only regression tests for Çankaya Arsa Değerleme KDS API (assumes original 350-row dataset + trained model)
import io
import os

import pandas as pd
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# --- meta / dataset ---
class TestMeta:
    def test_meta(self, s):
        d = s.get(f"{API}/meta").json()
        assert d["ready"] is True
        assert "Belirtilmemiş" in d["imar"]
        assert d["dataset"]["total"] == 350 and d["dataset"]["field"] == 350
        assert len(d["feature_info"]) == 17
        assert d["model"]["n_samples"] == 336

    def test_dataset_summary(self, s):
        d = s.get(f"{API}/dataset").json()
        sm = d["summary"]
        assert sm["total"] == 350 and sm["field"] == 350
        assert sm["cleaning"]["egitimde_kullanilan"] == 336
        assert set(sm["missing"]) >= {"imar", "emsal", "gabari", "tapu"}
        for r in d["preview"]:
            assert "ilan_no" not in r and "url" not in r

    def test_reset_sample_removed(self, s):
        assert s.post(f"{API}/dataset/reset-sample").status_code in (404, 405)

    def test_context(self, s):
        d = s.get(f"{API}/context").json()
        kinds = {f["properties"]["kind"] for f in d["features"]}
        assert "boundary" in kinds and "mahalle" in kinds


# --- listings / layers ---
class TestListings:
    def test_listings(self, s):
        d = s.get(f"{API}/listings").json()
        assert len(d) == 336
        assert all(r.get("baslik") is not None for r in d)
        assert any(r["imar"] == "Belirtilmemiş" for r in d)
        assert "ilan_no" not in d[0] and "url" not in d[0]

    def test_listings_filter_belirtilmemis(self, s):
        d = s.get(f"{API}/listings", params={"imar": "Belirtilmemiş"}).json()
        assert len(d) > 0 and all(r["imar"] == "Belirtilmemiş" for r in d)

    @pytest.mark.parametrize("kind", ["value", "index"])
    def test_layer_png(self, s, kind):
        r = s.get(f"{API}/layers/{kind}.png")
        assert r.status_code == 200 and r.content[:4] == b"\x89PNG"


# --- predict / price-check ---
class TestPredict:
    @pytest.mark.parametrize("lat,lon", [(39.863, 32.650), (39.91, 32.85)])
    def test_predict_inside(self, s, lat, lon):
        r = s.post(f"{API}/predict", json={"lat": lat, "lon": lon})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pred_m2"] > 0 and len(d["features"]) == 17 and d["factors"]

    def test_predict_outside(self, s):
        r = s.post(f"{API}/predict", json={"lat": 39.95, "lon": 32.5})
        assert r.status_code == 422
        assert "Çankaya" in r.json()["detail"]

    def test_price_check_default(self, s):
        dp = s.get(f"{API}/meta").json()["default_parcel"]
        r = s.post(f"{API}/price-check", json=dp | {"lat": 39.8629, "lon": 32.6503, "fiyat_tl": 18500000})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["label"] in ("Ucuz", "Makul", "Pahalı") and len(d["comparables"]) == 5

    def test_price_check_belirtilmemis(self, s):
        r = s.post(f"{API}/price-check", json={"lat": 39.8629, "lon": 32.6503, "fiyat_tl": 5e6, "alan_m2": 500,
                                               "imar": "Belirtilmemiş", "tapu": "Belirtilmemiş"})
        assert r.status_code == 200, r.text


# --- search / scenario ---
class TestSearchScenario:
    def test_search_budget(self, s):
        d = s.get(f"{API}/search", params={"budget_max": 60e6, "limit": 200}).json()
        assert d["count"] > 200 and len(d["results"]) == 200
        assert all(r["fiyat_tl"] <= 60e6 for r in d["results"])
        ratios = [r["ratio"] for r in d["results"]]
        assert ratios == sorted(ratios)

    def test_scenario_station(self, s):
        r = s.post(f"{API}/scenario", json={"stations": [{"lat": 39.85, "lon": 32.70}]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert "mean_change_pct" in d["stats"] and len(d["top_listings"]) == 10
        assert s.get(f"{BASE_URL}{d['image']}").status_code == 200


# --- model report ---
class TestModel:
    def test_report(self, s):
        d = s.get(f"{API}/model/report").json()
        assert set(d["results"]) == {"RandomForest", "XGBoost", "LightGBM"} or len(d["results"]) == 3
        assert "cleaning" in d
        assert any("moran" in k.lower() for k in d), list(d)


# --- downloads ---
class TestDownloads:
    @pytest.mark.parametrize("name", ["valuation_results.csv", "regression_dataset.csv", "value_points.csv", "value_points.geojson",
                                      "value_points.gpkg", "data_dictionary.md", "model_report.json", "template.csv"])
    def test_download_200(self, s, name):
        r = s.get(f"{API}/download/{name}")
        assert r.status_code == 200 and len(r.content) > 50
        if name in ("valuation_results.csv", "value_points.csv", "value_points.geojson"):
            txt = r.content.decode("utf-8-sig")
            assert "ilan_no" not in txt and "sahibinden.com" not in txt and '"url"' not in txt

    def test_regression_columns(self, s):
        df = pd.read_csv(io.BytesIO(s.get(f"{API}/download/regression_dataset.csv").content), encoding="utf-8-sig")
        for c in ["ilan_no", "latitude", "longitude", "x", "y", "unit_tl_m2"]:
            assert c in df.columns
        assert len(df.columns) >= 6 + 17 and len(df) == 336

    def test_value_points_cols(self, s):
        df = pd.read_csv(io.BytesIO(s.get(f"{API}/download/value_points.csv").content), encoding="utf-8-sig")
        assert "ilan_no" not in df.columns and "url" not in df.columns
