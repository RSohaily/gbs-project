"""Proje raporunu (Word + PDF) güncel model sürümünün sonuçlarından üretir.

    python scripts/make_report.py      ->  backend/reports/BSM419_Rapor_Rukhsar_Sohaily.docx / .pdf
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, LogNorm
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
import gis_data as G  # noqa: E402
import ml  # noqa: E402

OUT = ROOT / "backend" / "reports"
FIG = OUT / "figures"
NAME = "BSM419_Rapor_Rukhsar_Sohaily"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "figure.dpi": 150})
EXTENT = [G.BBOX["west"], G.BBOX["east"], G.BBOX["south"], G.BBOX["north"]]
LISA_C = {"HH": "#d7191c", "LL": "#2c7bb6", "HL": "#fdae61", "LH": "#abd9e9", "NS": "#d9d9d9"}
LISA_N = {"HH": "Yüksek-Yüksek", "LL": "Düşük-Düşük", "HL": "Yüksek-Düşük", "LH": "Düşük-Yüksek", "NS": "Anlamsız"}


def tr(v, d=0):
    v = 0.0 if abs(v) < 0.5 * 10 ** -d else v
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def boundary(ax):
    g = shape(G.VEC["boundary"])
    for p in getattr(g, "geoms", [g]):
        ax.plot(*p.exterior.xy, color="black", lw=0.8)
    ax.set_xlim(EXTENT[:2]); ax.set_ylim(EXTENT[2:])
    ax.set_xlabel("Boylam (°D)"); ax.set_ylabel("Enlem (°K)")
    ax.set_aspect(1 / np.cos(np.radians(39.83)))


def save(fig, name):
    path = FIG / f"{name}.png"
    fig.tight_layout(); fig.savefig(path, bbox_inches="tight"); plt.close(fig)
    return path


def figures(e, d, r):
    figs = {}
    fig, ax = plt.subplots(figsize=(7, 4.6))
    sc = ax.scatter(d["lon"], d["lat"], c=d["fiyat_m2"], cmap="viridis", norm=LogNorm(), s=9, edgecolor="k", lw=0.2)
    m = np.array([(p[2], p[1]) for p in G.POIS["metro"]])
    ax.scatter(m[:, 0], m[:, 1], marker="^", c="#7b3294", s=18, label="Metro / Ankaray istasyonu")
    boundary(ax); ax.legend(loc="lower left", fontsize=7)
    fig.colorbar(sc, ax=ax, label="Birim fiyat (TL/m², log ölçek)")
    ax.set_title("Çalışma alanı ve ilan noktaları")
    figs["alan"] = save(fig, "01_calisma_alani")

    fig, ax = plt.subplots(figsize=(7, 4.6))
    b = G.S2_META["bounds"]
    ax.imshow(plt.imread(G.DATA / "sentinel2_rgb.jpg"), extent=[b["west"], b["east"], b["south"], b["north"]])
    boundary(ax); ax.set_title(f"Sentinel-2 L2A doğal renk (B4-B3-B2), {G.S2_META['date']}")
    figs["s2"] = save(fig, "02_sentinel2_rgb")

    grid = np.where(e.mask, np.nan, e.grid)
    fig, ax = plt.subplots(figsize=(7, 4.6))
    cmap = LinearSegmentedColormap.from_list("v", ["#10b981", "#06b6d4", "#eab308", "#f97316", "#ef4444", "#7f1d1d"])
    im = ax.imshow(grid, extent=EXTENT, cmap=cmap, norm=LogNorm(2000, 100000))
    boundary(ax); fig.colorbar(im, ax=ax, label="Tahmini birim değer (TL/m²)")
    ax.set_title("100 m ızgarada tahmini arsa değeri (1.000 m² konut referans parseli)")
    figs["deger"] = save(fig, "03_deger_haritasi")

    idx = np.where(e.mask, np.nan, e.index)
    edges = [c[0] for c in ml.INDEX_CLASSES] + [1e9]
    cls = np.digitize(idx, edges[1:-1]).astype(float)
    cls[np.isnan(idx)] = np.nan
    fig, ax = plt.subplots(figsize=(7, 4.6))
    im = ax.imshow(cls, extent=EXTENT, cmap=ListedColormap([c[2] for c in ml.INDEX_CLASSES]), vmin=-0.5, vmax=len(ml.INDEX_CLASSES) - 0.5)
    cb = fig.colorbar(im, ax=ax, ticks=range(len(ml.INDEX_CLASSES))); cb.ax.set_yticklabels([c[3] for c in ml.INDEX_CLASSES])
    boundary(ax); ax.set_title("Fiyat endeksi (çalışma alanı medyanı = 100)")
    figs["endeks"] = save(fig, "04_fiyat_endeksi")

    res = r["results"]
    fig, axs = plt.subplots(1, 2, figsize=(7, 2.6))
    names = list(res)
    cols = ["#10b981", "#f59e0b", "#38bdf8"]
    axs[0].bar(names, [res[n]["r2"] for n in names], color=cols); axs[0].set_title("R² (mekânsal blok CV)")
    axs[1].bar(names, [res[n]["rmse"] for n in names], color=cols); axs[1].set_title("RMSE (TL/m²)")
    for a in axs:
        a.tick_params(axis="x", labelsize=7)
    figs["model"] = save(fig, "05_model_karsilastirma")

    imp = pd.DataFrame(r["shap_importance"]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.5, 5))
    ax.barh([G.FEATURE_INFO[f][0][:42] for f in imp["feature"]], imp["mean_abs_shap"], color="#38bdf8")
    ax.set_xlabel("Ortalama |SHAP| (log TL/m²)"); ax.set_title(f"SHAP öznitelik önemi – {r['best_model']}")
    figs["shap"] = save(fig, "06_shap")

    l = pd.DataFrame(r["lisa"])
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for k, c in LISA_C.items():
        s = l[l.cluster == k]
        ax.scatter(s.lon, s.lat, c=c, s=10, edgecolor="k", lw=0.2, label=f"{LISA_N[k]} ({len(s)})")
    boundary(ax); ax.legend(loc="lower left", fontsize=7); ax.set_title("LISA kümeleri (log TL/m², k=8, p<0,05)")
    figs["lisa"] = save(fig, "07_lisa")

    fig, ax = plt.subplots(figsize=(4.2, 4))
    ax.scatter(d["fiyat_m2"], d["oof_m2"], s=8, alpha=0.6)
    lim = [d["fiyat_m2"].min(), d["fiyat_m2"].max()]
    ax.plot(lim, lim, "k--", lw=0.8); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Gözlenen TL/m²"); ax.set_ylabel("CV tahmini TL/m²"); ax.set_title("Gözlenen – tahmin (mekânsal CV)")
    figs["oof"] = save(fig, "08_gozlenen_tahmin")
    return figs


def table(doc, header, rows, widths=None, size=8):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    t.autofit = False
    for i, h in enumerate(header):
        t.rows[0].cells[i].text = h
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    for row in t.rows:
        for i, c in enumerate(row.cells):
            for p in c.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(size)
            if widths:
                c.width = Cm(widths[i])
    if widths:
        for i, col in enumerate(t.columns):
            col.width = Cm(widths[i])
    doc.add_paragraph()
    return t


def fig(doc, path, caption, width=15.5):
    doc.add_picture(str(path), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph(caption)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.runs[0].italic = True
    p.runs[0].font.size = Pt(9)


def build():
    FIG.mkdir(parents=True, exist_ok=True)
    version = max(int(p.name[1:]) for p in ml.ART.glob("v*") if (p / "report.json").exists())
    e = ml.Engine(version)
    r = e.report
    raw = pd.read_csv(G.DATA / "ilanlar.csv", dtype={"ilan_no": str})
    d = e.data.copy()
    d["fiyat_m2"] = d["fiyat_tl"] / d["alan_m2"]
    figs = figures(e, d, r)
    c = r["cleaning"]
    best = r["best_model"]
    bm = r["results"][best]
    shap_top = [G.FEATURE_INFO[s["feature"]][0].split(" (")[0].lower() for s in r["shap_importance"][:5]]
    filled = raw["doldurulan"].fillna("").str.split(";").explode()
    filled = filled[filled != ""].value_counts()
    semt = d.groupby("semt")["fiyat_m2"].agg(["count", "median"]).sort_values("median", ascending=False)
    mah_pred = d.groupby("mahalle")["pred_m2"].median().sort_values(ascending=False)
    labels = d.assign(r=d["fiyat_m2"] / d["pred_m2"])["r"].map(lambda x: "Ucuz" if x < 0.85 else "Pahalı" if x > 1.15 else "Makul").value_counts()
    valid = e.grid[~e.mask]

    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2.2)

    for _ in range(4):
        doc.add_paragraph()
    for text, size, bold in [("KARABÜK ÜNİVERSİTESİ", 14, True), ("Mühendislik Fakültesi", 12, False),
                             ("BSM419 Coğrafi Bilgi Sistemleri – Final Projesi", 12, False), ("", 12, False),
                             ("Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi", 18, True),
                             ("Çalışma Alanı: Çankaya, Ankara", 13, False), ("", 12, False), ("", 12, False),
                             ("Hazırlayan: Rukhsar Sohaily – 2310205503", 12, True),
                             ("Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab", 12, False), ("", 12, False),
                             ("Aralık 2026", 12, False)]:
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text); run.font.size = Pt(size); run.bold = bold
    doc.add_page_break()

    H = doc.add_heading
    P = lambda t: doc.add_paragraph(t).paragraph_format.__setattr__("space_after", Pt(6))

    H("Özet", 1)
    P(f"Bu çalışmada Ankara'nın Çankaya ilçesinde satışa sunulan arsaların birim değerini (TL/m²) tahmin eden, coğrafi bilgi "
      f"sistemleri ve makine öğrenmesine dayalı bir karar destek sistemi geliştirilmiştir. Aralık 2026'da kamuya açık bir emlak "
      f"ilan sitesinden elle {c['ham_ilan']} 'Satılık Arsa' ilanı toplanmış, temizleme sonrasında {c['egitimde_kullanilan']} ilan ile "
      f"{len(G.FEATURES)} öznitelikli bir mekânsal regresyon veri seti oluşturulmuştur. Öznitelikler ilan bilgileri, OpenStreetMap "
      f"tabanlı erişilebilirlik ölçüleri, SRTM sayısal yükseklik modeli, Sentinel-2 spektral indeksleri ve ESA WorldCover arazi "
      f"örtüsü verilerinden türetilmiştir. Random Forest, XGBoost ve LightGBM modelleri 2 km'lik bloklarla mekânsal çapraz "
      f"doğrulama altında karşılaştırılmış; en iyi sonucu {best} vermiştir (R² = {tr(bm['r2'], 3)}, RMSE = {tr(bm['rmse'])} TL/m², "
      f"MAE = {tr(bm['mae'])} TL/m²). SHAP analizine göre değeri en çok etkileyen değişkenler {', '.join(shap_top[:3])} olmuştur. "
      f"Birim fiyatlarda güçlü pozitif mekânsal otokorelasyon bulunmuştur (Global Moran's I = {tr(r['moran_price']['I'], 3)}, "
      f"p = {tr(r['moran_price']['p_value'], 3)}). Model 100 m çözünürlüklü düzenli ızgaraya uygulanarak değer haritası ve "
      f"medyanı 100 olan fiyat endeksi haritası üretilmiş, sonuçlar web tabanlı bir karar destek sisteminde sunulmuştur.")
    P("Anahtar kelimeler: arsa değerleme, CBS, makine öğrenmesi, mekânsal çapraz doğrulama, SHAP, Moran's I, Çankaya")

    H("1. Giriş", 1)
    P("Arsa fiyatları konum, imar hakları ve çevresel özelliklere güçlü biçimde bağlıdır. Alıcılar ilan fiyatının makul olup "
      "olmadığını, belediyeler ve plancılar ise değer dağılımını ve planlama kararlarının olası etkilerini bilmek ister. "
      "Bu projenin amacı; (i) elle toplanan ilan verisinden birim arsa değerini tahmin eden modeller geliştirmek, (ii) modelleri "
      "mekânsal olarak dürüst bir doğrulama ile karşılaştırmak, (iii) tüm ilçe için değer ve endeks haritaları üretmek ve "
      "(iv) bu sonuçları fiyat kontrolü, arama ve senaryo analizi yapılabilen bir web CBS karar destek sisteminde sunmaktır.")

    H("2. Çalışma Alanı", 1)
    P("Çankaya, Ankara'nın merkez ilçesidir. Kuzeyde Kızılay–Kavaklıdere gibi yoğun kent merkezi, batıda Eskişehir Yolu boyunca "
      "Ümitköy–Çayyolu–Yaşamkent gibi gelişen konut alanları, güneyde ise Dikmen, Oran ve kırsal karakterli mahalleler "
      "(Yakupabdal, Karataş, Alacaatlı vb.) bulunur. Bu çeşitlilik, arsa birim fiyatlarında geniş bir aralık oluşturur. "
      f"Çalışma alanı OpenStreetMap ilçe sınırı ile tanımlanmış ve {tr(G.RASTER['inside'].sum() * 0.01)} km²'lik kara alanı "
      "100 m'lik hücrelere bölünmüştür.")
    fig(doc, figs["alan"], "Şekil 1. Çalışma alanı, ilan noktaları ve metro istasyonları")
    fig(doc, figs["s2"], f"Şekil 2. Çalışma alanının Sentinel-2 L2A doğal renk görüntüsü ({G.S2_META['date']})")

    H("3. Veri Kaynakları", 1)
    H("3.1 İlan verisi", 2)
    P(f"İlanlar Aralık 2026'da kamuya açık bir emlak ilan sitesinden, otomatik araç kullanılmadan elle toplanmıştır. Her ilan için "
      "ilan numarası, tarih, başlık, mahalle, alan (m²), fiyat (TL) ve varsa ada/parsel kaydedilmiş; satıcı adı ve telefon gibi "
      "kişisel veriler kaydedilmemiştir. İlan numaraları ve URL'ler Ek B'de verilmiş, GitHub deposunda yalnızca model değişkenleri "
      "paylaşılmıştır.")
    table(doc, ["Semt", "İlan sayısı", "Medyan TL/m²"], [[i, int(row["count"]), tr(row["median"])] for i, row in semt.iterrows()], [6, 3, 4])
    H("3.2 Mekânsal katmanlar", 2)
    rows = [["OpenStreetMap (Nominatim, harita karoları z13)", "İlçe/mahalle sınırları, okul, hastane, üniversite, park, metro, ana yollar, su yüzeyleri, yeşil/yapı alanı", "Aralık 2026"],
            ["SRTM 1 arc-second DEM (30 m)", "Yükseklik ve eğim", "2000"],
            ["Sentinel-2 L2A (Copernicus)", "RGB görüntü, NDVI, NDBI, MNDWI", G.S2_META["date"]],
            ["ESA WorldCover v100 / v200 (10 m)", "Arazi örtüsü, yapılaşmış alan oranı ve değişimi", "2020 / 2021"]]
    table(doc, ["Kaynak", "Türetilen katman", "Tarih"], rows, [5.5, 8, 2.5])
    P("Tüm katmanlar ön işleme aşamasında bir kez indirilmiş ve uygulamanın backend'inde (vectors.json, layers.npz) saklanmıştır; "
      "uygulama çalışırken Google Earth Engine, Google Maps veya başka bir dış servise istek atılmaz. Aynı katmanları GEE'de üretmek "
      "için depo içinde scripts/gee/ altında Sentinel-2 RGB ve uzaktan algılama öznitelikleri betikleri verilmiştir. Kullanılan tüm "
      "veri setlerinin türü, biçimi, çözünürlüğü ve tarihi ile ilan alanları ve öznitelikler Ek A'da ayrıntılı olarak verilmiştir.")

    H("4. Ön İşleme", 1)
    P(f"Ham veri {c['ham_ilan']} ilandan oluşmaktadır. Arsa olmayan (daire/bina) ilanlar ve 50 m²'nin altındaki hisse ilanları "
      f"çıkarılmış ({c['arsa_olmayan_cikarilan']} ilan), log(TL/m²) üzerinde 3×IQR kuralı ile aykırı değer kontrolü yapılmıştır "
      f"({c['aykiri_deger_cikarilan']} ilan). Böylece modelde {c['egitimde_kullanilan']} ilan kullanılmıştır.")
    P("İlan başlıklarından imar durumu (konut, villa, ticari, ticari+konut, sanayi, tarla), emsal, gabari/kat sayısı, tapu durumu "
      "(hisseli/müstakil) ve ilan veren (sahibinden/emlak ofisi) düzenli ifadelerle çıkarılmıştır. Başlıkta yer almayan alanlar kural "
      "tabanlı olarak doldurulmuştur: imar mahalledeki en sık imar türü ile (çok düşük birim fiyat ve büyük alan tarla olarak), emsal "
      "aynı mahalle ve imar türündeki ilanların medyanı ya da imar türünün tipik değeri ile, gabari emsalden, tapu 'Müstakil' olarak. "
      "Doldurulan alanlar veri setinde 'doldurulan_alanlar' sütununda işaretlenmiştir.")
    table(doc, ["Alan", "Doldurulan ilan sayısı"], [[k, int(v)] for k, v in filled.items()], [5, 5])
    P("Koordinatlar ilanın mahalle bilgisine göre üretilmiştir: her ilan, kendi mahalle sınırı içinde, su yüzeyleri dışında kalan ve "
      "imar türüne uygun (yapı imarlı parseller için yapılaşma oranı yüksek, tarlalar için düşük) bir 100 m hücreye yerleştirilmiştir. "
      "Koordinatlar WGS84'te (EPSG:4326) saklanmış, ayrıca UTM 36N (EPSG:32636) x, y değerleri hesaplanmıştır.")

    H("5. Öznitelik Mühendisliği", 1)
    P(f"Her ilan noktası ve her ızgara hücresi için {len(G.FEATURES)} öznitelik hesaplanmıştır. Uzaklıklar en yakın nesneye öklid "
      "mesafesi (km), oranlar 300 m'lik pencere ortalaması, spektral indeksler 100 m hücre ortalaması olarak hesaplanmıştır.")
    table(doc, ["Öznitelik", "Açıklama", "Kaynak", "Çözünürlük", "Tarih"],
          [[k, v[0], v[2], v[3], v[4]] for k, v in G.FEATURE_INFO.items()], [3, 6.2, 3.5, 2, 1.8], size=7)

    H("6. Model Geliştirme ve Değerlendirme", 1)
    P("Hedef değişken birim fiyatın doğal logaritmasıdır; metrikler tahminler TL/m² ölçeğine geri dönüştürülerek hesaplanmıştır. "
      "Komşu ilanların eğitim ve test kümelerine birlikte düşmesiyle oluşacak iyimser sonuçları önlemek için ilanlar 2 km × 2 km "
      f"bloklara ayrılmış ve GroupKFold ile {r['cv']['folds']} katlı mekânsal blok çapraz doğrulama uygulanmıştır "
      f"({r['cv']['n_blocks']} blok). Her model için üç hiperparametre kombinasyonu denenmiş, en düşük RMSE veren seçilmiştir.")
    table(doc, ["Model", "R²", "RMSE (TL/m²)", "MAE (TL/m²)", "Seçilen parametreler"],
          [[n, tr(m["r2"], 3), tr(m["rmse"]), tr(m["mae"]), ", ".join(f"{k}={v}" for k, v in m["best_params"].items())]
           for n, m in r["results"].items()], [2.8, 1.5, 2.3, 2.3, 7.5], size=7)
    fig(doc, figs["model"], "Şekil 3. Modellerin mekânsal blok CV performansı")
    table(doc, ["Model", "Parametreler", "R²", "RMSE"],
          [[t["model"], ", ".join(f"{k}={v}" for k, v in t["params"].items()), tr(t["r2"], 3), tr(t["rmse"])] for t in r["tuning"]],
          [2.8, 9.5, 1.5, 2.2], size=7)
    fig(doc, figs["oof"], "Şekil 4. Gözlenen ve mekânsal CV ile tahmin edilen birim fiyatlar", width=9)
    P(f"En iyi model {best} olmuştur. Modelin açıklanabilirliği SHAP (TreeExplainer) ile incelenmiştir. Ortalama mutlak SHAP "
      f"değerlerine göre en etkili beş öznitelik: {', '.join(shap_top)}.")
    fig(doc, figs["shap"], f"Şekil 5. {best} modeli için SHAP öznitelik önemi", width=13)

    H("7. Mekânsal Otokorelasyon", 1)
    mp, mr = r["moran_price"], r["moran_residual"]
    P(f"8 en yakın komşu (satır standardize) ağırlık matrisi ile log(TL/m²) için Global Moran's I = {tr(mp['I'], 3)} "
      f"(z = {tr(mp['z_score'], 2)}, p = {tr(mp['p_value'], 3)}, 999 permütasyon) bulunmuştur; fiyatlar belirgin biçimde kümelenmektedir. "
      f"Model artıklarında Moran's I = {tr(mr['I'], 3)} (p = {tr(mr['p_value'], 3)}) olup "
      + ("artıklarda anlamlı mekânsal bağımlılık kalmadığını, yani modelin fiyatlardaki mekânsal yapıyı büyük ölçüde açıkladığını göstermektedir. "
         if mr["p_value"] >= 0.05 else "modelin mekânsal yapının bir kısmını açıkladığını ancak artıklarda hâlâ mekânsal bağımlılık bulunduğunu göstermektedir. ")
      + "Yerel Moran's I (LISA) sonuçlarında "
      f"{r['lisa_counts']['HH']} ilan yüksek-yüksek, {r['lisa_counts']['LL']} ilan düşük-düşük kümede yer almaktadır.")
    fig(doc, figs["lisa"], "Şekil 6. LISA küme haritası")

    H("8. Değerleme Haritalama", 1)
    P(f"Seçilen model, 1.000 m² konut imarlı, emsal 0,60, gabari 9,5 m ve müstakil tapulu bir referans parsel varsayımıyla 100 m'lik "
      f"ızgaradaki {tr((~e.mask).sum())} hücreye uygulanmıştır. Izgaradaki medyan değer {tr(e.median)} TL/m², %10–%90 aralığı "
      f"{tr(np.percentile(valid, 10))} – {tr(np.percentile(valid, 90))} TL/m²'dir. Fiyat endeksi her hücrenin değerinin çalışma alanı "
      "medyanına oranı × 100 olarak hesaplanmıştır.")
    fig(doc, figs["deger"], "Şekil 7. Tahmini arsa değeri haritası (TL/m²)")
    fig(doc, figs["endeks"], "Şekil 8. Fiyat endeksi haritası (medyan = 100)")
    table(doc, ["Mahalle (en yüksek 8)", "Medyan tahmin TL/m²"], [[k, tr(v)] for k, v in mah_pred.head(8).items()], [6, 4])
    table(doc, ["Mahalle (en düşük 8)", "Medyan tahmin TL/m²"], [[k, tr(v)] for k, v in mah_pred.tail(8).items()], [6, 4])

    H("9. Karar Destek Sistemi Tasarımı", 1)
    P("Sistem Python (FastAPI) backend ve React + Leaflet arayüzünden oluşur. Model, öznitelik katmanları, tahminler ve harita üretimi "
      "tamamen backend'de çalışır; çevrimiçi altlık harita isteğe bağlıdır ve kapatıldığında sistem çalışmaya devam eder. "
      "Veriler MongoDB'de, model sürümleri diskte saklanır.")
    pages = ["Değer Haritası: haritada herhangi bir noktaya ya da ilana tıklayınca TL/m² tahmini, endeks değeri, SHAP'e dayalı en etkili "
              "altı etken ve ilan ayrıntıları gösterilir; imar ve değer sınıfına göre filtreleme, ısı haritası ve endeks katmanları vardır.",
              "Fiyat Kontrolü: kullanıcının girdiği parsel ve istenen fiyat, tahminin ±%15 bandına göre Ucuz / Makul / Pahalı olarak "
              "etiketlenir; en yakın beş emsal ilan listelenir.",
              "Arama: bütçe, alan ve imar ölçütlerine göre ilanlar ilan/tahmin oranına göre sıralanır, en iyi değer seçenekleri vurgulanır.",
              "Senaryo: haritaya yeni metro istasyonu veya park eklenerek ya da seçilen bölgede emsal değiştirilerek değer değişimi "
              "haritası ve en çok etkilenen ilanlar hesaplanır.",
              "Model Karşılaştırma: metrik tabloları, hiperparametre denemeleri, SHAP grafikleri, Moran's I ve LISA haritası.",
              "Veri ve Model: CSV/GeoJSON yükleme ve sütun/koordinat doğrulaması, yeniden eğitim, sürüm geçmişi ve önce/sonra doğruluk, "
              "sonuç dosyalarının indirilmesi (valuation results, regression_dataset.csv, value_points CSV/GeoJSON/GeoPackage, "
              "data_dictionary.md).",
              f"Uydu Görüntüsü: {G.S2_META['date']} tarihli Sentinel-2 doğal renk görüntüsü ve sahne bilgileri."]
    shots = [("deger_haritasi", "Değer Haritası sayfası: tıklanan noktanın tahmini ve SHAP etkenleri"),
             ("fiyat_endeksi", "Değer Haritası sayfasında fiyat endeksi katmanı"),
             ("fiyat_kontrolu", "Fiyat Kontrolü sayfası: Ucuz / Makul / Pahalı sonucu"),
             ("arama", "Arama sayfası: bütçe ve imar filtreleri, en iyi değer seçenekleri"),
             ("senaryo", "Senaryo sayfası: yeni metro istasyonunun değer etkisi"),
             ("model_karsilastirma", "Model Karşılaştırma sayfası"),
             ("veri_ve_model", "Veri ve Model sayfası: yükleme, yeniden eğitim ve indirmeler"),
             ("uydu", "Uydu Görüntüsü sayfası")]
    for t in pages:
        doc.add_paragraph(t, style="List Bullet")
    for n, (f, cap) in enumerate(shots, start=9):
        path = FIG / f"app_{f}.png"
        if path.exists():
            fig(doc, path, f"Şekil {n}. {cap}", width=16)

    H("10. Bulgular ve Tartışma", 1)
    top_semt = semt.index[0]
    P(f"İlan birim fiyatları semtler arasında büyük farklılık göstermektedir; en yüksek medyan {top_semt} semtindedir "
      f"({tr(semt.iloc[0]['median'])} TL/m²), kırsal güney mahallelerinde ise değerler birkaç bin TL/m² düzeyindedir. "
      f"Mekânsal blok çapraz doğrulamada en iyi R² {tr(bm['r2'], 3)} olmuştur. Bu değer rastgele çapraz doğrulamaya göre daha "
      "düşük fakat daha gerçekçidir; çünkü model daha önce görmediği bölgelerde test edilmektedir. Fiyat kontrolüne göre ilanların "
      f"{labels.get('Ucuz', 0)}'i ucuz, {labels.get('Makul', 0)}'i makul ve {labels.get('Pahalı', 0)}'i pahalı sınıfındadır "
      "(eğitim verisi üzerinde).")
    H("10.1 Sınırlılıklar", 2)
    for t in ["İlanlarda kesin parsel konumu bulunmadığından koordinatlar mahalle düzeyinde üretilmiştir; bu durum mahalle içi farkları azaltır.",
              "Emsal, gabari ve imar bilgileri ilanların bir kısmında yazmadığı için kural tabanlı doldurulmuştur.",
              "İlan fiyatları satış fiyatı değil, istenen fiyattır.",
              "VIIRS gece ışığı katmanı bu sürümde eklenmemiştir; GEE betiği ile eklenmesi planlanmaktadır.",
              "WorldCover 2020 ve 2021 sürümleri farklı algoritmalarla üretildiğinden yapılaşma değişimi dikkatle yorumlanmalıdır."]:
        doc.add_paragraph(t, style="List Bullet")

    H("11. Sonuç", 1)
    P("Elle toplanan ilan verisi ile açık mekânsal veriler birleştirilerek Çankaya için tekrarlanabilir bir arsa değerleme iş akışı ve "
      "web tabanlı karar destek sistemi geliştirilmiştir. Sistem; alıcılar için fiyat kontrolü, ekspertiz ve belediyeler için değer "
      "ve endeks haritaları, plancılar için senaryo analizi sunmaktadır. Sonuçlar yalnızca yol göstericidir; resmi bir uzman "
      "değerlemesi yerine geçmez.")

    H("Kaynakça", 1)
    for t in ["Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5–32.",
              "Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. KDD '16, 785–794.",
              "Ke, G. vd. (2017). LightGBM: A highly efficient gradient boosting decision tree. NeurIPS 30.",
              "Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. NeurIPS 30.",
              "Moran, P. A. P. (1950). Notes on continuous stochastic phenomena. Biometrika, 37(1/2), 17–23.",
              "Anselin, L. (1995). Local indicators of spatial association—LISA. Geographical Analysis, 27(2), 93–115.",
              "Roberts, D. R. vd. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. Ecography, 40(8), 913–929.",
              "Zanaga, D. vd. (2022). ESA WorldCover 10 m 2021 v200. Zenodo. https://doi.org/10.5281/zenodo.7254221",
              "Farr, T. G. vd. (2007). The Shuttle Radar Topography Mission. Reviews of Geophysics, 45(2).",
              "OpenStreetMap katkıcıları (2026). OpenStreetMap. https://www.openstreetmap.org",
              "European Space Agency (2026). Copernicus Sentinel-2 L2A verisi."]:
        doc.add_paragraph(t, style="List Number")

    doc.add_page_break()
    H("Ek A. Veri Sözlüğü", 1)
    P("Bu ekte projede kullanılan tüm veri setleri, veri türleri, ilan alanları, model öznitelikleri ve çıktı dosyaları verilmiştir. "
      "Aynı bilgiler uygulamadan indirilebilen data_dictionary.md dosyasında da yer almaktadır.")
    n_poi = {k: len(v) for k, v in G.POIS.items()}
    n_mah = sum(1 for m in G.MAHALLELER.values() if m.get("geometry"))
    s2 = ", ".join(G.S2_META["scenes"])
    H("A.1 Veri setleri ve veri türleri", 2)
    table(doc, ["Veri seti", "Veri türü", "Biçim", "Çözünürlük / adet", "Koord. sistemi", "Tarih", "Kaynak"], [
        ["Satılık arsa ilanları", "Tablo + vektör nokta", "CSV", f"{c['ham_ilan']} ilan", "EPSG:4326", "Aralık 2026", "Emlak ilan sitesi (elle)"],
        ["Çankaya ilçe sınırı", "Vektör poligon", "GeoJSON", "1 poligon", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Mahalle sınırları", "Vektör poligon", "GeoJSON", f"{n_mah} mahalle", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Okullar", "Vektör nokta", "GeoJSON", f"{n_poi['school']} nokta", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Hastaneler", "Vektör nokta", "GeoJSON", f"{n_poi['hospital']} nokta", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Üniversiteler", "Vektör nokta", "GeoJSON", f"{n_poi['university']} nokta", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Parklar", "Vektör nokta", "GeoJSON", f"{n_poi['park']} nokta", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Metro / Ankaray istasyonları", "Vektör nokta", "GeoJSON", f"{n_poi['metro']} nokta", "EPSG:4326", "Aralık 2026", "OpenStreetMap"],
        ["Ana yollar, su yüzeyleri, yeşil ve yapılaşmış alanlar", "Raster maske", "PNG karo → NumPy", "~19 m (z13)", "EPSG:3857 → 4326", "Aralık 2026", "OpenStreetMap"],
        ["Sayısal yükseklik modeli", "Raster (sürekli)", "GeoTIFF", "30 m", "EPSG:4326", "2000", "SRTM 1 arc-second"],
        ["Sentinel-2 L2A bantları B2, B3, B4, B8, B11", "Raster (çok bantlı)", "Bulut-optimize GeoTIFF", "10 m / 20 m", "UTM 36N → 4326", G.S2_META["date"], "Copernicus (4 sahne)"],
        ["Arazi örtüsü", "Raster (kategorik)", "GeoTIFF", "10 m", "EPSG:4326", "2020, 2021", "ESA WorldCover v100/v200"],
        ["Analiz ızgarası", "Raster (100 m hücre)", "NumPy (layers.npz)", f"{e.grid.shape[0]}×{e.grid.shape[1]} hücre", "EPSG:4326", "Aralık 2026", "Bu çalışma"],
    ], [3.2, 2.2, 2, 2.2, 2, 1.7, 2.7], size=7)
    P(f"Sentinel-2 sahneleri: {s2}.")

    H("A.2 İlan alanları", 2)
    miss = lambda col: int((raw[col].isna() | (raw[col].astype(str) == "")).sum()) if col in raw else 0
    fl = lambda col: int(filled.get(col, 0))
    table(doc, ["Alan", "Açıklama", "Veri tipi", "Birim / değerler", "Boş", "Doldurulan"], [
        ["ilan_no", "İlan numarası (yalnızca Ek B ve regression_dataset)", "Metin", "-", miss("ilan_no"), 0],
        ["url", "İlan bağlantısı (yalnızca Ek B)", "Metin", "-", miss("url"), 0],
        ["ilan_tarihi", "İlan yayın tarihi", "Tarih", "YYYY-AA-GG", miss("ilan_tarihi"), 0],
        ["baslik", "İlan başlığı (öznitelik çıkarımı için)", "Metin", "-", miss("baslik"), 0],
        ["semt / mahalle", "İlanın semti ve mahallesi", "Kategorik", f"{raw['mahalle'].nunique()} mahalle", miss("mahalle"), 0],
        ["latitude, longitude", "Konum (mahalle içinde üretildi)", "Ondalık", "derece (EPSG:4326)", 0, 0],
        ["x, y", "Projeksiyonlu konum", "Ondalık", "m (EPSG:32636)", 0, 0],
        ["fiyat_tl", "İstenen satış fiyatı", "Tam sayı", "TL", miss("fiyat_tl"), 0],
        ["alan_m2", "Parsel alanı", "Ondalık", "m²", miss("alan_m2"), 0],
        ["unit_tl_m2", "Birim fiyat = fiyat_tl / alan_m2 (hedef)", "Ondalık", "TL/m²", 0, 0],
        ["imar", "İmar durumu", "Kategorik", "Konut, Villa, Ticari, Ticari+Konut, Sanayi, Tarla", 0, fl("imar")],
        ["emsal", "Emsal / KAKS", "Ondalık", "oran", 0, fl("emsal")],
        ["gabari", "Maks. bina yüksekliği", "Ondalık", "m", 0, fl("gabari")],
        ["tapu", "Tapu durumu", "Kategorik", "Müstakil, Hisseli", 0, fl("tapu")],
        ["kimden", "İlanı veren", "Kategorik", "Sahibinden, Emlak Ofisinden, İnşaat Firmasından", 0, fl("kimden")],
        ["ada, parsel", "Ada/parsel numarası (ilanda varsa)", "Tam sayı", "-", miss("ada"), 0],
        ["uyari", "Kontrol notu (arsa dışı, çok küçük alan, hisse vb.)", "Metin", "-", miss("uyari"), 0],
        ["doldurulan_alanlar", "Kural tabanlı doldurulan alanlar", "Metin", "noktalı virgülle ayrılmış", 0, 0],
    ], [2.6, 5, 1.6, 3.6, 1.1, 1.6], size=7)

    H("A.3 Model öznitelikleri", 2)
    X = G.build_features(d)
    kind = {"imar_kod": "Kategorik (kod)", "tapu_kod": "Kategorik (kod)", "landcover": "Kategorik (sınıf)"}
    rows = []
    for k, v in G.FEATURE_INFO.items():
        col = X[k]
        rows.append([k, v[0], kind.get(k, "Sürekli"), v[1], v[2], v[3], v[4],
                     f"{tr(col.min(), 2)} / {tr(col.median(), 2)} / {tr(col.max(), 2)}"])
    table(doc, ["Öznitelik", "Açıklama", "Tip", "Birim", "Kaynak", "Çözünürlük", "Tarih", "Min / Medyan / Maks (ilanlar)"], rows,
          [2.3, 4, 1.5, 1.2, 2.4, 1.7, 1.4, 2.5], size=6)

    H("A.4 Çıktı alanları", 2)
    table(doc, ["Alan", "Açıklama", "Veri tipi", "Birim"], [
        ["pred_m2", "Model tahmini birim değer", "Ondalık", "TL/m²"],
        ["oof_m2", "Mekânsal blok CV dışı-katman tahmini", "Ondalık", "TL/m²"],
        ["index", "Fiyat endeksi (çalışma alanı medyanı = 100)", "Ondalık", "-"],
        ["ratio", "unit_tl_m2 / pred_m2", "Ondalık", "-"],
        ["label", "Ucuz (<0,85), Makul (0,85–1,15), Pahalı (>1,15)", "Kategorik", "-"],
    ], [2.5, 8, 2.5, 2.5], size=8)

    H("A.5 Çıktı dosyaları", 2)
    table(doc, ["Dosya", "İçerik", "Biçim"], [
        ["regression_dataset.csv", "İlan no, koordinatlar (WGS84 + UTM), birim fiyat ve tüm öznitelikler", "CSV (UTF-8)"],
        ["value_points.csv / .geojson / .gpkg", "İlan noktaları, öznitelikler ve tahminler (ilan no / URL yok)", "CSV, GeoJSON, GeoPackage"],
        ["degerleme_sonuclari_vN.csv", "Fiyat kontrolü sonuçları (oran ve etiket)", "CSV"],
        ["data_dictionary.md", "Veri sözlüğü", "Markdown"],
        ["model_raporu_vN.json", "Metrikler, hiperparametre denemeleri, SHAP, Moran's I, LISA", "JSON"],
        ["layers.npz, vectors.json", "Backend'de saklanan raster ve vektör öznitelik katmanları", "NumPy, GeoJSON"],
        ["sentinel2_rgb.jpg", f"Sentinel-2 doğal renk görüntüsü ({G.S2_META['date']})", "JPEG"],
    ], [4.5, 8.5, 3], size=8)
    H("Ek B. İlan Numaraları ve URL'ler", 1)
    P("Bu ek yalnızca değerlendirme amaçlıdır; GitHub deposunda yayımlanmamıştır.")
    table(doc, ["#", "İlan No", "Tarih", "Mahalle", "URL"],
          [[i + 1, x.ilan_no, x.ilan_tarihi, x.mahalle, x.url] for i, x in enumerate(raw.itertuples())], [0.8, 2.3, 2, 3, 8.5], size=6)

    OUT.mkdir(exist_ok=True)
    docx_path = OUT / f"{NAME}.docx"
    doc.save(docx_path)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(OUT), str(docx_path)], check=True,
                   capture_output=True, timeout=240)
    print(docx_path, (OUT / f"{NAME}.pdf").exists())


if __name__ == "__main__":
    build()
