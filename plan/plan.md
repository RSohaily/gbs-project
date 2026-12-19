# Ankara Gölbaşı Arsa Değerleme – CBS ve Makine Öğrenmesi Karar Destek Sistemi

A Turkish-language web GIS app that estimates land value (TL/m²) anywhere in the study area with its own trained models, and helps buyers, appraisers and planners check prices and explore value maps.
It covers the "Karar Destek Sistemi" part of the BSM419 final project, plus the model comparison, value map and price index that feed it.

## Who it's for
- The BSM419 group (Rukhsar Sohaily – 2310205503, Theint Chue San – 2210205535) and the grader, Dr. Öğr. Üyesi Sohaib K. M. Abujayyab
- People buying land who want to know if the asking price is fair
- Appraisers, municipalities and planners who want value maps and what-if scenarios

## Core features and experience
- **Header on every page**: project title, both members' names and numbers, "Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab", and a clear note that results are guidance only and not an official appraisal by a licensed expert.
- **Value map**: click anywhere or on a listing point to see the estimated TL/m², the main factors behind it, and listing details (imar, m², fiyat, emsal, gabari, tapu, kimden, date).
- **Fair price check**: enter or pick a parcel (location, m², imar, asking price); the app labels it Ucuz / Makul / Pahalı using a ±15% band.
- **Search**: filter listings by budget, area and imar; best-value options are highlighted on the map.
- **Filters and layers**: by imar and value class; heat map of predicted value on a regular grid.
- **Price index map**: each grid cell as an index where the study-area median = 100, with a clear legend.
- **Scenarios**: change emsal, or drop a new metro station or park on the map, and see how predicted values change around it.
- **Model comparison page**: Random Forest, XGBoost and LightGBM compared with R² and RMSE (TL/m²) under spatial block cross-validation, tuning results, SHAP explanation of the best model, Global Moran's I and a LISA map.
- **Upload new data**: CSV or GeoJSON matching a downloadable template, with column and coordinate checks and clear error messages.
- **Retrain**: retrain on uploaded data, rerun predictions, and show before/after accuracy, model version and date, with updated maps and index.
- **Downloads**: valuation results, regression_dataset.csv, value_points GeoJSON/GeoPackage, and data_dictionary.md.
- Everything (model, feature layers, predictions, map generation) runs on the app's own backend; no Google Earth Engine or Maps calls while running. An online basemap is optional and the app works without it.

## User flow
1. Open the app and land on the value map of Gölbaşı with listing points and the heat map.
2. Click a spot or a listing to see its estimated value and details.
3. Go to "Fiyat Kontrolü", enter a parcel and asking price, and get Ucuz / Makul / Pahalı.
4. Use "Arama" to find good-value parcels within a budget.
5. Try "Senaryo" to add a metro station or park and see value changes.
6. On "Veri ve Model", upload the real hand-collected listings, retrain, compare before/after accuracy, and download results.

## UI/UX feel
Clean, map-first professional GIS tool: large map with a side panel, readable Turkish labels, clear legends and colour classes for value and index. All text in Turkish.

## Implementation phases
- **Phase 1 (MVP, built now)**: the full web app above with sample listings, bundled feature layers, three trained models with comparison, SHAP, Moran's I/LISA, grid value map, price index, fair price check, search, scenarios, upload + retrain with versioning, downloads, and the required names/disclaimer on every page.
- **Phase 2**: swap in the group's real hand-collected listings and real GEE-exported layers (NDVI, NDBI, MNDWI, VIIRS, elevation, slope, land cover) and retrain; add a page showing the Sentinel-2 RGB image of the study area with its date.
- **Phase 3**: help preparing the GitHub repository (README with names, numbers, advisor, hosted link, DOI badge), notebooks, and the report outline; hosting the app on a public URL.

## Assumptions
- **Listings are not collected by me.** The assignment forbids bots and automated scraping and requires manual collection from public listing sites, so the group must collect the 300+ listings themselves. Until then the app runs on 300+ realistic **sample listings, clearly labelled as sample data** on screen, and the real file replaces them through the upload page.
- Study area is **Gölbaşı district, Ankara** (Ankara is a province; Gölbaşı has many "Satılık Arsa" listings). Can be changed to another Ankara district.
- At least 15 features are used: listing details (imar, emsal, gabari, m², tapu) plus distances to city centre, main roads, transit, schools, hospitals, parks and lake/river, and remote-sensing style values. Distance layers come from OpenStreetMap data stored in the app; remote-sensing layers are sample values stored in the app until the group uploads GEE exports.
- No seller names or phone numbers are stored; listing URLs and İlan No are kept in the data but excluded from the public download set, as the assignment requires.
- Grid resolution is 100 m for responsiveness (30 m is possible later).
- Fair price band is ±15%; price index uses study-area median = 100.
- No login; anyone with the link can use every feature, including upload and retrain.
- Course name on screen follows the assignment PDF: BSM419 Coğrafi Bilgi Sistemleri, Karabük Üniversitesi.
