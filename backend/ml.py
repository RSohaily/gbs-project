"""Model training (RF/XGBoost/LightGBM), spatial block CV, SHAP, Moran's I/LISA, grid prediction and map rendering."""
import io
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from lightgbm import LGBMRegressor
from PIL import Image
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from xgboost import XGBRegressor

from gis_data import (BBOX, DEFAULT_PARCEL, FEATURES, GRID_DLAT, GRID_DLON, RASTER, build_features, grid_coords,
                      grid_spatial, to_km)

ART = Path(__file__).parent / "artifacts"
ART.mkdir(exist_ok=True)

TUNING = {
    "Random Forest": [dict(n_estimators=300, max_depth=None, min_samples_leaf=1, max_features=1.0),
                      dict(n_estimators=300, max_depth=14, min_samples_leaf=2, max_features=0.6),
                      dict(n_estimators=300, max_depth=10, min_samples_leaf=3, max_features=0.4)],
    "XGBoost": [dict(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8),
                dict(n_estimators=500, max_depth=3, learning_rate=0.05, subsample=0.9, colsample_bytree=0.7),
                dict(n_estimators=300, max_depth=6, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8)],
    "LightGBM": [dict(n_estimators=400, num_leaves=15, learning_rate=0.05, min_child_samples=10, subsample=0.8, subsample_freq=1, colsample_bytree=0.8),
                 dict(n_estimators=500, num_leaves=7, learning_rate=0.05, min_child_samples=8, colsample_bytree=0.7),
                 dict(n_estimators=300, num_leaves=31, learning_rate=0.05, min_child_samples=15, colsample_bytree=0.8)],
}


def make_model(name, params):
    if name == "Random Forest":
        return RandomForestRegressor(random_state=42, n_jobs=4, **params)
    if name == "XGBoost":
        return XGBRegressor(random_state=42, n_jobs=4, **params)
    return LGBMRegressor(random_state=42, n_jobs=4, verbose=-1, **params)


def spatial_blocks(lat, lon, size_km=2.0):
    x, y = to_km(lat, lon)
    return (np.floor(x / size_km).astype(int) * 1000 + np.floor(y / size_km).astype(int))


def metrics(y_true, y_pred):
    return {"r2": float(r2_score(y_true, y_pred)), "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
            "mae": float(mean_absolute_error(y_true, y_pred))}


def spatial_cv(name, params, X, ylog, groups, k=5):
    oof = np.zeros(len(X))
    for tr, te in GroupKFold(n_splits=k).split(X, ylog, groups):
        m = make_model(name, params).fit(X.iloc[tr], ylog[tr])
        oof[te] = m.predict(X.iloc[te])
    return oof


def knn_weights(lat, lon, k=8):
    x, y = to_km(lat, lon)
    d = np.hypot(x[:, None] - x[None], y[:, None] - y[None])
    np.fill_diagonal(d, np.inf)
    return np.argsort(d, axis=1)[:, :k]


def morans(values, nbrs, perms=999, seed=1):
    rng = np.random.default_rng(seed)
    z = values - values.mean()
    m2 = (z ** 2).mean()
    lag = z[nbrs].mean(axis=1)
    I = float((z * lag).sum() / (z ** 2).sum())
    sims = np.array([(zp * zp[nbrs].mean(axis=1)).sum() / (zp ** 2).sum() for zp in (rng.permutation(z) for _ in range(perms))])
    p = float((np.sum(sims >= I) + 1) / (perms + 1))
    EI = -1 / (len(z) - 1)
    z_score = float((I - EI) / sims.std())
    local = z / m2 * lag
    n, k = nbrs.shape
    sim_idx = rng.integers(0, n, size=(n, 499, k))
    sim_local = (z / m2)[:, None] * z[sim_idx].mean(axis=2)
    larger = (sim_local >= local[:, None]).sum(axis=1)
    larger = np.minimum(larger, 499 - larger)
    lp = (larger + 1) / 500
    quad = np.where(z > 0, np.where(lag > 0, "HH", "HL"), np.where(lag > 0, "LH", "LL"))
    cls = np.where(lp < 0.05, quad, "NS")
    return {"I": I, "p_value": p, "z_score": z_score, "expected_I": EI}, local, lp, cls


def clean_for_training(df):
    n0 = len(df)
    flags = df["uyari"].fillna("").astype(str) if "uyari" in df else pd.Series("", index=df.index)
    df = df[~flags.str.contains("apartment_not_land") & (df["alan_m2"] >= 50)]
    n1 = len(df)
    u = np.log(df["fiyat_tl"] / df["alan_m2"])
    q1, q3 = np.percentile(u, [25, 75])
    df = df[(u >= q1 - 3 * (q3 - q1)) & (u <= q3 + 3 * (q3 - q1))]
    return df.reset_index(drop=True), {"ham_ilan": n0, "arsa_olmayan_cikarilan": n0 - n1, "kural": "arsa olmayan ilanlar ve 50 m² altı hisseler çıkarıldı",
                                       "aykiri_deger_cikarilan": n1 - len(df), "egitimde_kullanilan": len(df)}


def train_pipeline(df, version, prev_metrics=None, log=print):
    t0 = time.time()
    df, cleaning = clean_for_training(df)
    X = build_features(df)
    y = (df["fiyat_tl"] / df["alan_m2"]).values
    ylog = np.log(y)
    groups = spatial_blocks(df["lat"].values, df["lon"].values)
    k = min(5, len(np.unique(groups)))
    tuning, results, oofs = [], {}, {}
    for name, grid in TUNING.items():
        best = None
        for params in grid:
            oof = np.exp(spatial_cv(name, params, X, ylog, groups, k))
            met = metrics(y, oof)
            tuning.append({"model": name, "params": params, **met})
            if best is None or met["rmse"] < best[1]["rmse"]:
                best = (params, met, oof)
        results[name] = {"best_params": best[0], **best[1]}
        oofs[name] = best[2]
        log(f"{name}: R2={best[1]['r2']:.3f} RMSE={best[1]['rmse']:.0f}")
    best_name = min(results, key=lambda n: results[n]["rmse"])
    model = make_model(best_name, results[best_name]["best_params"]).fit(X, ylog)
    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(X)
    shap_imp = sorted([{"feature": f, "mean_abs_shap": float(np.abs(sv[:, i]).mean())} for i, f in enumerate(FEATURES)],
                      key=lambda r: -r["mean_abs_shap"])
    shap_dep = {f: [{"x": float(X[f].iloc[j]), "shap": float(sv[j, i])} for j in range(len(X)) if pd.notna(X[f].iloc[j])]
                for i, f in enumerate(FEATURES) if f in [s["feature"] for s in shap_imp[:4]]}
    nbrs = knn_weights(df["lat"].values, df["lon"].values)
    g_price, _, lp, cls = morans(ylog, nbrs)
    resid = ylog - np.log(oofs[best_name])
    g_resid, _, _, _ = morans(resid, nbrs)
    lisa = [{"lat": float(df.lat[i]), "lon": float(df.lon[i]), "cluster": str(cls[i]), "p": float(lp[i]),
             "fiyat_m2": float(y[i])} for i in range(len(df))]
    report = {
        "version": version, "trained_at": pd.Timestamp.now(tz="UTC").isoformat(), "n_samples": int(len(df)),
        "n_features": len(FEATURES), "features": FEATURES, "best_model": best_name, "results": results, "tuning": tuning,
        "cv": {"method": "Mekânsal blok çapraz doğrulama (2 km bloklar, GroupKFold)", "folds": int(k),
               "n_blocks": int(len(np.unique(groups))), "target": "log(TL/m²) ile eğitim, metrikler TL/m² ölçeğinde"},
        "shap_importance": shap_imp, "shap_dependence": shap_dep,
        "moran_price": g_price, "moran_residual": g_resid, "lisa": lisa,
        "lisa_counts": {c: int((cls == c).sum()) for c in ["HH", "LL", "HL", "LH", "NS"]},
        "data_source": "saha" if (df.get("kaynak", pd.Series(["saha"])) == "saha").all() else "yuklenen", "cleaning": cleaning,
        "prev_metrics": prev_metrics, "train_seconds": round(time.time() - t0, 1),
    }
    preds = np.exp(model.predict(X))
    vdir = ART / f"v{version}"
    vdir.mkdir(exist_ok=True)
    joblib.dump(model, vdir / "model.joblib")
    df.assign(pred_m2=preds, oof_m2=oofs[best_name]).to_pickle(vdir / "data.pkl")
    (vdir / "report.json").write_text(json.dumps(report, ensure_ascii=False, default=str))
    return report


class Engine:
    """Holds the active model version in memory."""

    def __init__(self, version):
        vdir = ART / f"v{version}"
        self.version = version
        self.model = joblib.load(vdir / "model.joblib")
        self.report = json.loads((vdir / "report.json").read_text())
        self.data = pd.read_pickle(vdir / "data.pkl")
        self.explainer = shap.TreeExplainer(self.model)
        self.LAT, self.LON = grid_coords()
        self.mask = ~RASTER["inside"] | RASTER["water"]
        self.grid_spatial = grid_spatial()
        self.grid = self.predict_grid()
        valid = self.grid[~self.mask]
        self.median = float(np.median(valid))
        self.index = self.grid / self.median * 100
        self.data["index"] = self.data["pred_m2"] / self.median * 100
        self.scenarios = {}

    def grid_X(self, spatial, emsal=None):
        X = spatial.copy()
        X["alan_m2"] = DEFAULT_PARCEL["alan_m2"]
        X["emsal"] = DEFAULT_PARCEL["emsal"] if emsal is None else emsal
        X["gabari"] = DEFAULT_PARCEL["gabari"]
        X["imar_kod"] = 0
        X["tapu_kod"] = 0
        return X[FEATURES]

    def predict_grid(self, spatial=None, emsal=None):
        X = self.grid_X(self.grid_spatial if spatial is None else spatial, emsal)
        return np.exp(self.model.predict(X)).reshape(self.LAT.shape)

    def predict_df(self, df):
        X = build_features(df)
        return np.exp(self.model.predict(X)), X

    def explain(self, X_row):
        sv = self.explainer.shap_values(X_row)[0]
        order = np.argsort(-np.abs(sv))[:6]
        return [{"feature": FEATURES[i], "value": float(X_row.iloc[0, i]), "shap": float(sv[i]),
                 "effect_pct": float((np.exp(sv[i]) - 1) * 100)} for i in order]

    def cell_value(self, lat, lon):
        i = int((BBOX["north"] - lat) / GRID_DLAT)
        j = int((lon - BBOX["west"]) / GRID_DLON)
        if 0 <= i < self.grid.shape[0] and 0 <= j < self.grid.shape[1]:
            return float(self.grid[i, j])
        return None


VALUE_STOPS = [(2000, (16, 185, 129)), (5000, (6, 182, 212)), (12000, (234, 179, 8)), (25000, (249, 115, 22)),
               (50000, (239, 68, 68)), (100000, (127, 29, 29))]
VALUE_CLASSES = [(0, 5000, "#10b981", "< 5.000"), (5000, 15000, "#06b6d4", "5.000 – 15.000"), (15000, 30000, "#eab308", "15.000 – 30.000"),
                 (30000, 60000, "#f97316", "30.000 – 60.000"), (60000, 1e12, "#ef4444", "> 60.000")]
INDEX_CLASSES = [(0, 70, "#047857", "< 70"), (70, 85, "#34d399", "70 – 85"), (85, 115, "#3b82f6", "85 – 115"),
                 (115, 130, "#fbbf24", "115 – 130"), (130, 200, "#f97316", "130 – 200"), (200, 1e12, "#dc2626", "> 200")]


def value_class(v):
    for i, (lo, hi, _, _) in enumerate(VALUE_CLASSES):
        if lo <= v < hi:
            return i
    return len(VALUE_CLASSES) - 1


def _hex(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _png(rgba):
    buf = io.BytesIO()
    Image.fromarray(rgba.astype(np.uint8), "RGBA").save(buf, "PNG")
    return buf.getvalue()


def render_value(grid, mask, alpha=200):
    lv = np.log(np.clip(grid, VALUE_STOPS[0][0], VALUE_STOPS[-1][0]))
    xs = np.log([s[0] for s in VALUE_STOPS])
    rgba = np.zeros(grid.shape + (4,))
    for c in range(3):
        rgba[..., c] = np.interp(lv, xs, [s[1][c] for s in VALUE_STOPS])
    rgba[..., 3] = np.where(mask, 0, alpha)
    return _png(rgba)


def render_classes(arr, mask, classes, alpha=200):
    rgba = np.zeros(arr.shape + (4,))
    for lo, hi, col, _ in classes:
        sel = (arr >= lo) & (arr < hi)
        rgba[sel, :3] = _hex(col)
    rgba[..., 3] = np.where(mask, 0, alpha)
    return _png(rgba)


def render_delta(delta_pct, mask):
    t = np.clip(delta_pct / 25.0, -1, 1)
    rgba = np.zeros(delta_pct.shape + (4,))
    pos, neg = t > 0, t < 0
    rgba[pos, 0], rgba[pos, 1], rgba[pos, 2] = 250, 250 - 150 * t[pos], 60
    rgba[neg, 0], rgba[neg, 1], rgba[neg, 2] = 60, 130, 246
    a = np.clip(np.abs(t) * 3, 0, 1) * 230
    rgba[..., 3] = np.where(mask | (np.abs(delta_pct) < 0.5), 0, a)
    return _png(rgba)
