// Uzaktan algılama öznitelikleri – her ilan noktası çevresinde (300 m tampon) ortalamalar
// 1) value_points.csv dosyasını Assets > New > CSV ile 'value_points' adıyla yükleyin (latitude/longitude sütunları).
// 2) Aşağıdaki asset yolunu kendi kullanıcı adınızla değiştirin ve çalıştırın.

var points = ee.FeatureCollection('users/KULLANICI_ADI/value_points');
var bolge = points.geometry().bounds().buffer(2000);

var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(bolge).filterDate('2026-06-01', '2026-09-30')
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 10)).median();

var ndvi = s2.normalizedDifference(['B8', 'B4']).rename('ndvi');
var ndbi = s2.normalizedDifference(['B11', 'B8']).rename('ndbi');
var mndwi = s2.normalizedDifference(['B3', 'B11']).rename('mndwi');

var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG')
  .filterDate('2025-01-01', '2025-12-31').select('avg_rad').median().rename('viirs');

var dem = ee.Image('USGS/SRTMGL1_003').rename('elevation');
var slope = ee.Terrain.slope(dem).rename('slope');

var lc = ee.ImageCollection('ESA/WorldCover/v200').first().rename('landcover');
var builtPct = lc.eq(50).rename('built_pct');

var ghsl2000 = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2000').select('built_surface');
var ghsl2020 = ee.Image('JRC/GHSL/P2023A/GHS_BUILT_S/2020').select('built_surface');
var builtChange = ghsl2020.subtract(ghsl2000).rename('built_change');

var stack = ndvi.addBands([ndbi, mndwi, viirs, dem, slope, builtPct, builtChange]);

var buffered = points.map(function (f) { return f.buffer(300); });
var means = stack.reduceRegions({collection: buffered, reducer: ee.Reducer.mean(), scale: 30});
var modes = lc.reduceRegions({collection: buffered, reducer: ee.Reducer.mode(), scale: 10});

Export.table.toDrive({collection: means, description: 'rs_features_mean', fileFormat: 'CSV'});
Export.table.toDrive({collection: modes, description: 'rs_landcover_mode', fileFormat: 'CSV'});

// Izgara katmanları (uygulamanın backend'inde saklanmak üzere GeoTIFF)
Export.image.toDrive({
  image: stack.toFloat(), description: 'cankaya_rs_stack_30m',
  region: bolge, scale: 30, maxPixels: 1e10
});
