// Çankaya (Ankara) – Sentinel-2 RGB görüntüsü
// GEE Code Editor'a yapıştırıp çalıştırın. Konsolda görüntü tarihi yazdırılır.

var ilceler = ee.FeatureCollection('FAO/GAUL/2015/level2');
var cankaya = ilceler.filter(ee.Filter.and(
  ee.Filter.eq('ADM1_NAME', 'Ankara'),
  ee.Filter.eq('ADM2_NAME', 'Cankaya')
));

var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(cankaya)
  .filterDate('2026-06-01', '2026-09-30')
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 5))
  .sort('CLOUDY_PIXEL_PERCENTAGE');

var img = s2.first().clip(cankaya);
print('Görüntü tarihi:', ee.Date(img.get('system:time_start')).format('YYYY-MM-dd'));
print('Görüntü kimliği:', img.get('system:index'));

Map.centerObject(cankaya, 11);
Map.addLayer(img, {bands: ['B4', 'B3', 'B2'], min: 0, max: 3000}, 'Sentinel-2 RGB');
Map.addLayer(ee.Image().paint(cankaya, 0, 2), {palette: 'yellow'}, 'Çankaya sınırı');

Export.image.toDrive({
  image: img.select(['B4', 'B3', 'B2']),
  description: 'cankaya_sentinel2_rgb',
  region: cankaya.geometry(),
  scale: 10,
  maxPixels: 1e10
});
