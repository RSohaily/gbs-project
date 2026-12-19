# MUTATING flow: upload(append) -> retrain -> reset-original -> retrain. Run serially: pytest -n 0 this_file
import os
import time

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"


def wait_train(s, timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = s.get(f"{API}/retrain/status").json()
        if not st["running"]:
            return st
        time.sleep(2)
    raise AssertionError("training timeout")


class TestDatasetFlow:
    s = requests.Session()

    def test_1_upload_template_append(self):
        tpl = self.s.get(f"{API}/download/template.csv").content
        r = self.s.post(f"{API}/upload", files={"file": ("TEST_tpl.csv", tpl, "text/csv")}, data={"mode": "append"}).json()
        assert r["ok"] is True, r
        assert r["inserted"] == 2 and r["total"] == 352

    def test_2_upload_outside(self):
        csv = ("lat,lon,fiyat_tl,alan_m2,imar,emsal,gabari,tapu,ilan_tarihi\n"
               "41.0,29.0,1000000,500,Konut,,,Müstakil,2026-12-01\n")
        r = self.s.post(f"{API}/upload", files={"file": ("TEST_out.csv", csv.encode(), "text/csv")}, data={"mode": "append"}).json()
        assert r["ok"] is False and any("Çankaya" in e for e in r["errors"]), r
        assert self.s.get(f"{API}/meta").json()["dataset"]["total"] == 352

    def test_3_retrain(self):
        v0 = self.s.get(f"{API}/meta").json()["model"]["version"]
        assert self.s.post(f"{API}/retrain").status_code == 200
        assert self.s.post(f"{API}/retrain").status_code == 409
        st = wait_train(self.s)
        assert st["error"] is None, st
        m = self.s.get(f"{API}/meta").json()["model"]
        assert m["version"] == v0 + 1 and m["n_samples"] == 338

    def test_4_reset_and_retrain(self):
        r = self.s.post(f"{API}/dataset/reset-original").json()
        assert r["ok"] and r["total"] == 350
        assert self.s.post(f"{API}/retrain").status_code == 200
        st = wait_train(self.s)
        assert st["error"] is None
        m = self.s.get(f"{API}/meta").json()
        assert m["dataset"]["total"] == 350 and m["model"]["n_samples"] == 336 and m["model"]["data_source"] == "saha"
