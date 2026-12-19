# PRD – Ankara Gölbaşı Arsa Değerleme (BSM419 Final Projesi)

## Original problem
"can you do this for me?" + BSM419_Final_Projesi_2026_Parsel_Degerleme.pdf. Approved plan: Turkish web GIS decision support system for land valuation (TL/m²) in Gölbaşı, Ankara with own trained models.

## Users
BSM419 group (Rukhsar Sohaily 2310205503, Theint Chue San 2210205535), grader Dr. Öğr. Üyesi Sohaib K. M. Abujayyab, land buyers, appraisers, planners.

## Architecture
- Backend FastAPI: gis_data.py (study area, OSM-traced lakes/roads/POIs, sample RS layers, 20 features, sample listing generator), ml.py (RF/XGB/LGBM, 2 km spatial block GroupKFold CV, tuning, SHAP, Moran's I/LISA, 100 m grid, PNG rendering), server.py (API). Model artifacts in backend/artifacts/v{n}; listings + model_versions in MongoDB. Bootstrap seeds 340 sample listings and trains v1 if missing.
- Frontend React + react-leaflet + recharts: pages Değer Haritası, Fiyat Kontrolü, Arama, Senaryo, Model Karşılaştırma, Veri ve Model. Optional OSM basemap toggle.

## Implemented (2026-12-11)
- Header with names/numbers/advisor/disclaimer on every page; sample-data banner
- Value map: click estimate + SHAP factors, listing details, imar & value-class filters, heat grid, price index (median=100)
- Fair price check (±15%), comparables; search with best-value highlight
- Scenarios: metro station, park, emsal (zone or whole area), delta map + affected listings
- Model comparison, tuning table, SHAP bar/dependence, Moran's I (price+residuals), LISA map
- Upload CSV/GeoJSON with validation (PII columns dropped), retrain with versions + before/after, downloads (CSV, regression_dataset, GeoJSON, GPKG, data_dictionary.md, report, template)

## Backlog
- P1: Monotone constraints for distance features (avoid small negative deltas when adding station/park)
- P1: Gauge label overflow, Moran 3 decimals / comma separators, LISA map fitBounds, listing select limited to 200, search shows 200 of N without hint
- P2 (Phase 2): real hand-collected listings, real GEE layers upload, Sentinel-2 RGB page
- P3: GitHub README/DOI, notebooks, report outline, public hosting

## 2026-12-11 – Çankaya rebase
- Study area moved to Çankaya; 350 real listings (backend/data/cankaya_arsa_all.csv) prepared by scripts/build_layers.py
- Layers: Nominatim (boundary, mahalle, POIs), OSM tiles z13 (roads, water, green/built ratios), SRTM 30 m (elevation/slope)
- Missing imar/emsal/gabari/tapu/kimden filled by rules; tracked in `doldurulan` column; listings placed inside their mahalle polygon weighted by built ratio
- Only Rukhsar Sohaily shown; disclaimer as small footer; sample banner removed; README, GEE scripts, notebook added
- Remaining: upload warning in append mode, retrain status lag, upload mode validation, scenario metro extrapolation, emsal 0,6 → 0,60 formatting

## 2026-12-11 – Teacher requirements batch
- Real Sentinel-2 L2A (2026-09-12) NDVI/NDBI/MNDWI + RGB page (/uydu), ESA WorldCover landcover/built pct/change (scripts/build_rs_layers.py); 23 features; XGBoost R² 0.572
- Report generator scripts/make_report.py -> backend/reports/*.docx/pdf, served at /api/rapor/{name}
- Pending: VIIRS (needs GEE/Earthdata), GitHub push + Zenodo DOI, public hosting
- 2026-12-11: app screenshots (scripts/take_screenshots.py) added to report section 9 (Şekil 9–16); Hostinger VPS docker-compose deploy files added
