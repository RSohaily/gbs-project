# Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi

**Çalışma alanı:** Çankaya, Ankara  
**Ders:** BSM419 Coğrafi Bilgi Sistemleri – Karabük Üniversitesi  
**Hazırlayan:** Rukhsar Sohaily – 2310205503  
**Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.XXXXXXX.svg)](https://doi.org/10.5281/zenodo.XXXXXXX)

Canlı uygulama: `https://https://rdggty.work.gd/`

> Sonuçlar yalnızca yol göstericidir; resmi bir uzman değerlemesi yerine geçmez.

## Proje özeti

Çankaya ilçesinde Aralık 2026'da yayımlanmış 350 "Satılık Arsa" ilanı elle toplanmış, her ilan için birim fiyat
(`unit_tl_m2 = fiyat / m²`) hesaplanmış ve 23 öznitelikle mekânsal regresyon veri seti oluşturulmuştur.
Random Forest, XGBoost ve LightGBM modelleri mekânsal blok çapraz doğrulama ile karşılaştırılmış, en iyi model
SHAP ile açıklanmış ve 100 m'lik düzenli ızgarada değer haritası ile fiyat endeksi (medyan = 100) üretilmiştir.
Sonuçlar web tabanlı bir karar destek sisteminde sunulmaktadır.

## Klasör yapısı

```
backend/
  server.py          FastAPI servisi (tahmin, fiyat kontrolü, arama, senaryo, yükleme, yeniden eğitim, indirmeler)
  ml.py              model eğitimi, mekânsal CV, SHAP, Moran's I / LISA, ızgara tahmini ve harita üretimi
  gis_data.py        çalışma alanı katmanları ve öznitelik hesaplama
  data/              vektör (vectors.json) ve raster (layers.npz) katmanlar, kamuya açık ilan verisi
frontend/            React + Leaflet arayüzü
scripts/
  build_layers.py    OSM ve SRTM'den katmanları bir kez üretir, ilanları hazırlar
  build_rs_layers.py Sentinel-2 ve WorldCover katmanlarını 100 m ızgaraya örnekler
  make_report.py     proje raporunu (Word/PDF) güncel model sonuçlarından üretir
  gee/               Google Earth Engine betikleri (Sentinel-2 RGB, uzaktan algılama öznitelikleri)
notebooks/
  01_model_analizi.ipynb
```

## Veri

- **İlanlar:** Kamuya açık emlak sitesinden elle toplandı (otomatik araç kullanılmadı). Satıcı adı ve telefon kaydedilmedi.
  Konumlar ilanın bulunduğu mahallenin merkez noktasına göre kodlandı.
- **GitHub'daki veri:** `backend/data/ilanlar_public.csv` yalnızca modelin ihtiyaç duyduğu değişkenleri içerir
  (koordinat, fiyat, m², imar, emsal, gabari, tapu, tarih). İlan numaraları ve URL'ler rapor ekinde tutulmaktadır.
- **Öznitelik katmanları:** OpenStreetMap (uzaklıklar, yeşil alan ve yapılaşma oranları), SRTM 30 m (yükseklik, eğim),
  Sentinel-2 L2A 12.09.2026 (NDVI, NDBI, MNDWI, RGB görüntü), ESA WorldCover 2020/2021 (arazi örtüsü, yapılaşmış alan oranı ve değişimi).
  Kaynak, çözünürlük ve tarih bilgileri uygulamadan indirilebilen `data_dictionary.md` dosyasındadır.
- Uygulama çalışırken hiçbir dış servise (GEE, Google Maps vb.) istek atılmaz; tüm katmanlar `backend/data` altındadır.
  Çevrimiçi altlık harita isteğe bağlıdır ve kapatılabilir.

## Çalıştırma

```bash
# backend
cd backend
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8001     # MONGO_URL ve DB_NAME ortam değişkenleri gerekli

# frontend
cd frontend
yarn install
REACT_APP_BACKEND_URL=http://localhost:8001 yarn start
```

İlk açılışta veritabanı boşsa ilanlar yüklenir ve model otomatik eğitilir (~10 sn).
Katmanları yeniden üretmek için: `python scripts/build_layers.py` ve ardından `python scripts/build_rs_layers.py`.

## Uygulama sayfaları

| Sayfa | İçerik |
|---|---|
| Değer Haritası | Haritada herhangi bir noktaya/ilana tıklayınca TL/m² tahmini, endeks, SHAP etkenleri ve ilan ayrıntıları; imar ve değer sınıfı filtreleri; ısı haritası ve fiyat endeksi katmanları |
| Fiyat Kontrolü | İstenen fiyatı tahminle karşılaştırır: Ucuz / Makul / Pahalı (±%15) ve en yakın emsaller |
| Arama | Bütçe, alan ve imara göre ilan arama; en iyi değer seçenekleri haritada vurgulanır |
| Senaryo | Yeni metro istasyonu / park ekleme ve emsal değişikliğinin değer etkisi |
| Model Karşılaştırma | R², RMSE, MAE tablosu, hiperparametre denemeleri, SHAP, Global Moran's I ve LISA haritası |
| Uydu Görüntüsü | Çalışma alanının tarihli Sentinel-2 doğal renk görüntüsü |
| Veri ve Model | CSV/GeoJSON yükleme ve doğrulama, yeniden eğitim, sürüm geçmişi, önce/sonra doğruluk, indirmeler |

## Lisans

Kod MIT lisansı ile paylaşılmıştır. İlan verileri yalnızca akademik amaçla kullanılmıştır.

## Yayınlama (Hostinger VPS)

Uygulama Python backend ve MongoDB gerektirdiği için Hostinger'ın **VPS (KVM)** paketinde çalıştırılır; paylaşımlı web
hosting paketleri Python sunucusu çalıştırmaz. Önerilen: KVM 2 (2 vCPU, 8 GB RAM), Ubuntu 24.04 + Docker şablonu.

```bash
# VPS'e SSH ile bağlandıktan sonra
git clone https://github.com/<kullanici>/<depo>.git arsa && cd arsa
docker compose up -d --build          # mongo + backend + frontend (nginx, 80. port)
docker compose logs -f backend        # ilk açılışta model eğitimi ~15 sn
```

Ardından `http://<VPS-IP>` adresinden uygulama açılır. Alan adı bağlamak için Hostinger panelinde DNS → A kaydını VPS IP'sine
yönlendirin; HTTPS için VPS'te `certbot` ile ücretsiz sertifika alınabilir. Model sürümleri ve veritabanı Docker volume'larında
saklandığı için yeniden başlatmada kaybolmaz.
