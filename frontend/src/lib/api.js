import axios from "axios";

export const BACKEND = process.env.REACT_APP_BACKEND_URL;
export const api = axios.create({ baseURL: `${BACKEND}/api` });

const nf0 = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });
export const fmt = (v) => (v == null || Number.isNaN(v) ? "—" : nf0.format(v));
export const fmt2 = (v) => (v == null || Number.isNaN(v) ? "—" : nf2.format(v));
export const fmtTL = (v) => (v == null ? "—" : `${nf0.format(v)} TL`);
export const fmtPct = (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${nf2.format(v)}%`);
export const errMsg = (e) => e?.response?.data?.detail || e?.message || "Beklenmeyen hata";

export const LABEL_STYLE = {
  Ucuz: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  Makul: "bg-sky-500/15 text-sky-300 border-sky-500/40",
  "Pahalı": "bg-red-500/15 text-red-300 border-red-500/40",
};
export const LABEL_COLOR = { Ucuz: "#10b981", Makul: "#3b82f6", "Pahalı": "#ef4444" };

export const FEATURE_SHORT = {
  alan_m2: "Parsel alanı", emsal: "Emsal", gabari: "Gabari", imar_kod: "İmar durumu", tapu_kod: "Tapu durumu",
  dist_kizilay_km: "Kızılay'a uzaklık", dist_metro_km: "Metroya uzaklık", dist_road_km: "Ana yola uzaklık",
  dist_school_km: "Okula uzaklık", dist_hospital_km: "Hastaneye uzaklık", dist_university_km: "Üniversiteye uzaklık",
  dist_park_km: "Parka uzaklık", dist_water_km: "Su yüzeyine uzaklık", elevation_m: "Yükseklik", slope_deg: "Eğim",
  green_ratio: "Yeşil alan oranı (OSM)", built_ratio: "Yapılaşma oranı (OSM)", ndvi: "NDVI", ndbi: "NDBI", mndwi: "MNDWI",
  landcover: "Arazi örtüsü", wc_built_pct: "Yapılaşmış alan (WorldCover)", built_change: "Yapılaşma değişimi",
};

export const download = (name) => window.open(`${BACKEND}/api/download/${name}`, "_blank");
