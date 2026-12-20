"""Sınıf sunumu (10 slayt) üretir.

    python scripts/make_slides.py  ->  backend/reports/BSM419_Sunum_Rukhsar_Sohaily.pptx
"""
import json
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "backend"))
import ml  # noqa: E402

OUT = ROOT / "backend" / "reports"
FIG = OUT / "figures"
NAVY, INK, ACC, GREY, WHITE = (RGBColor(0x0F, 0x23, 0x3B), RGBColor(0x1F, 0x29, 0x37),
                               RGBColor(0xD9, 0x7A, 0x1E), RGBColor(0x6B, 0x72, 0x80), RGBColor(0xFF, 0xFF, 0xFF))
FONT = "Calibri"


def tr(v, d=0):
    s = f"{v:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def text(slide, x, y, w, h, lines, size=18, color=INK, bold=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r = p.add_run()
        r.text = line
        r.font.size, r.font.name, r.font.bold = Pt(size), FONT, bold
        r.font.color.rgb = color
    return tb


def bullets(slide, x, y, w, h, items, size=17):
    return text(slide, x, y, w, h, [f"•  {i}" for i in items], size)


def pic(slide, path, x, y, w=None, h=None):
    iw, ih = Image.open(path).size
    if w and h:
        if iw / ih > w / h:
            h2 = w * ih / iw; y += (h - h2) / 2; h = h2
        else:
            w2 = h * iw / ih; x += (w - w2) / 2; w = w2
    p = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    p.line.color.rgb = RGBColor(0xD1, 0xD5, 0xDB)
    return p


def caption(slide, x, y, w, s):
    text(slide, x, y, w, 0.4, s, 12, GREY)


def new(prs, title, num, notes):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), prs.slide_height)
    bar.fill.solid(); bar.fill.fore_color.rgb = ACC; bar.line.fill.background()
    text(s, 0.6, 0.35, 12, 0.8, title, 30, NAVY, True)
    line = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.15), Inches(1.2), Inches(0.06))
    line.fill.solid(); line.fill.fore_color.rgb = ACC; line.line.fill.background()
    text(s, 0.6, 7.0, 9, 0.4, "BSM419 Final Projesi · Rukhsar Sohaily", 11, GREY)
    text(s, 12.2, 7.0, 0.8, 0.4, f"{num}/10", 11, GREY)
    s.notes_slide.notes_text_frame.text = notes
    return s


def table(slide, x, y, w, rows, size=14):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(0.42 * len(rows))).table
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.cell(i, j)
            c.text = str(v)
            r = c.text_frame.paragraphs[0].runs[0]
            r.font.size, r.font.name, r.font.bold = Pt(size), FONT, i == 0
            r.font.color.rgb = WHITE if i == 0 else INK
            c.fill.solid()
            c.fill.fore_color.rgb = NAVY if i == 0 else (RGBColor(0xF3, 0xF4, 0xF6) if i % 2 else WHITE)


def main():
    r = json.loads(ml.latest_report_path().read_text()) if hasattr(ml, "latest_report_path") else None
    if r is None:
        import urllib.request
        r = json.load(urllib.request.urlopen("http://localhost:8001/api/model/report"))
    res, best = r["results"], r["best_model"]
    bm, mp, mr = res[best], r["moran_price"], r["moran_residual"]

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    # 1 Başlık
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
    pic(s, FIG / "03_deger_haritasi.png", 7.6, 0.9, 5.2, 5.7)
    text(s, 0.8, 1.4, 6.6, 0.5, "BSM419 · FİNAL PROJESİ", 14, ACC, True)
    text(s, 0.8, 1.9, 6.6, 2.4, "Çankaya Arsa Değerleme", 44, WHITE, True)
    text(s, 0.8, 3.6, 6.6, 1.4, "CBS ve Makine Öğrenmesi ile Karar Destek Sistemi", 22, WHITE)
    text(s, 0.8, 5.0, 6.6, 1.2, ["Rukhsar Sohaily", "2026"], 18, RGBColor(0xCB, 0xD5, 0xE1))
    s.notes_slide.notes_text_frame.text = ("Merhaba, projem Çankaya'daki arsaların m² değerini CBS katmanları ve "
                                           "makine öğrenmesiyle tahmin eden web tabanlı bir karar destek sistemi.")

    # 2 Problem ve amaç
    s = new(prs, "Problem ve Amaç", 2, "Arsa fiyatları ilan sitelerinde dağınık ve tutarsız. Amacım konuma bağlı "
            "faktörleri kullanarak bir arsanın makul m² değerini tahmin etmek ve alıcıya karar desteği vermek.")
    bullets(s, 0.6, 1.6, 6.0, 5, [
        "İlan fiyatları dağınık; bir arsanın ucuz mu pahalı mı olduğunu anlamak zor",
        "Arsa değeri büyük ölçüde konuma bağlı: ulaşım, okul, park, üniversite, imar",
        "Resmi ekspertiz pahalı ve zaman alıcı"], 18)
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(7.0), Inches(1.6), Inches(5.7), Inches(4.6))
    box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFD, 0xF3, 0xE7); box.line.color.rgb = ACC
    text(s, 7.3, 1.8, 5.2, 0.5, "Amaç", 20, ACC, True)
    bullets(s, 7.3, 2.4, 5.2, 3.8, [
        "Çankaya için 100 m çözünürlüklü arsa değer haritası",
        "İlan fiyatının adil olup olmadığını kontrol (±%15 bant)",
        "Bütçe / alan / imara göre arsa arama",
        "Metro, park ve imar değişikliği senaryoları"], 17)

    # 3 Çalışma alanı ve veri
    s = new(prs, "Çalışma Alanı ve Veri", 3, f"Gerçek ilan verisi 350 satır; arsa olmayan ve hisseli 14 ilan "
            f"çıkarıldı, {r['n_samples']} ilanla eğitim yapıldı. Her ilana mekânsal katmanlardan özellik eklendi.")
    pic(s, FIG / "01_calisma_alani.png", 0.6, 1.5, 6.6, 5.3)
    bullets(s, 7.6, 1.6, 5.3, 5.2, [
        "350 gerçek arsa ilanı (Çankaya, 2026)",
        f"Temizleme sonrası {r['n_samples']} ilan modelde",
        f"Medyan birim fiyat ≈ {tr(r['median_m2'])} TL/m²",
        "13 veri seti: mahalle sınırları, okul, hastane, üniversite, park, metro, yol, su, yükseklik",
        "Sentinel-2 uydu görüntüsü ve ESA WorldCover arazi örtüsü",
        f"Toplam {r['n_features']} model özelliği"], 16)

    # 4 Yöntem
    s = new(prs, "Yöntem", 4, "Akış: veri toplama, temizleme, mekânsal özellik üretimi, üç modelin mekânsal blok "
            "çapraz doğrulamayla karşılaştırılması, en iyi modelin ızgaraya uygulanması ve web uygulaması.")
    steps = [("1", "Veri", "İlanlar + CBS katmanları + uydu"), ("2", "Özellik", "Mesafe, yoğunluk, NDVI, NDBI, imar"),
             ("3", "Model", "Random Forest · XGBoost · LightGBM"), ("4", "Doğrulama", "2 km blok CV, SHAP, Moran's I"),
             ("5", "Çıktı", "100 m değer haritası + web uygulaması")]
    for i, (n, t, d) in enumerate(steps):
        x = 0.6 + i * 2.5
        b = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, Inches(x), Inches(2.0), Inches(2.4), Inches(1.1))
        b.fill.solid(); b.fill.fore_color.rgb = NAVY if i % 2 == 0 else ACC; b.line.fill.background()
        b.text_frame.text = f"{n}  {t}"
        rr = b.text_frame.paragraphs[0].runs[0]
        rr.font.size, rr.font.bold, rr.font.color.rgb, rr.font.name = Pt(15), True, WHITE, FONT
        text(s, x + 0.1, 3.3, 2.2, 1.5, d, 15)
    bullets(s, 0.6, 4.8, 12, 2, [
        "Hedef değişken: log(TL/m²); metrikler TL/m² ölçeğinde raporlandı",
        "Mekânsal blok çapraz doğrulama: komşu ilanlar aynı katmanda kalır, iyimser sonuç önlenir"], 16)

    # 5 Uzaktan algılama
    s = new(prs, "Uydu Verisi ve Mekânsal Özellikler", 5, "Sentinel-2 görüntüsünden yeşil alan, yapılaşma ve su "
            "indeksleri hesaplandı. Bunlar ilan başına özellik olarak modele girdi.")
    pic(s, FIG / "02_sentinel2_rgb.png", 0.6, 1.5, 6.4, 5.3)
    bullets(s, 7.4, 1.6, 5.5, 5.2, [
        "Sentinel-2, 12.09.2026 sahnesi (10 m)",
        "NDVI: bitki örtüsü",
        "NDBI ve yapılaşma yüzdesi",
        "MNDWI: su yüzeyleri",
        "ESA WorldCover arazi sınıfları",
        "Mesafe katmanları: metro, üniversite, okul, hastane, park, ana yol, Kızılay"], 16)

    # 6 Model sonuçları
    s = new(prs, "Model Karşılaştırması", 6, f"En iyi model {best}; R² {tr(bm['r2'], 3)}, RMSE yaklaşık "
            f"{tr(bm['rmse'])} TL/m². Mekânsal CV olduğu için bu değerler gerçekçi, rastgele CV daha yüksek çıkardı.")
    table(s, 0.6, 1.6, 6.4, [["Model", "R²", "RMSE (TL/m²)", "MAE (TL/m²)"]] +
          [[n, tr(m["r2"], 3), tr(m["rmse"]), tr(m["mae"])] for n, m in res.items()], 15)
    text(s, 0.6, 4.1, 6.4, 2.6, [f"En iyi model: {best}",
                                f"R² = {tr(bm['r2'], 3)}  ·  RMSE = {tr(bm['rmse'])} TL/m²",
                                "5 katlı, 2 km bloklu mekânsal çapraz doğrulama",
                                "Hiperparametreler ızgara aramasıyla seçildi"], 16)
    pic(s, FIG / "05_model_karsilastirma.png", 7.3, 1.5, 5.6, 5.3)

    # 7 Açıklanabilirlik
    top = r["shap_importance"][0]["feature"]
    s = new(prs, "Model Ne Öğrendi? SHAP ve Moran's I", 7, f"SHAP'a göre en etkili özellik {top}, ardından emsal "
            f"ve alan. Fiyatlarda güçlü mekânsal kümelenme var (I={tr(mp['I'], 2)}), ama model artıklarında kalmıyor "
            f"(I={tr(mr['I'], 3)}, p={tr(mr['p_value'], 2)}); yani model mekânsal yapıyı yakalıyor.")
    pic(s, FIG / "06_shap.png", 0.6, 1.5, 6.2, 4.6)
    pic(s, FIG / "07_lisa.png", 7.0, 1.5, 5.8, 4.6)
    text(s, 0.6, 6.25, 12.3, 0.7,
         f"Fiyat Moran's I = {tr(mp['I'], 3)} (p = {tr(mp['p_value'], 3)})  ·  Artık Moran's I = {tr(mr['I'], 3)} "
         f"(p = {tr(mr['p_value'], 3)})  →  artıklarda mekânsal örüntü kalmadı", 15, NAVY, True)

    # 8 Değer haritası
    s = new(prs, "Değer Haritası ve Fiyat Endeksi", 8, "Model 100 m ızgaraya uygulandı. Sağda endeks haritası: "
            "çalışma alanı medyanı 100 kabul edildi; 150 medyanın %50 üstü demek.")
    pic(s, FIG / "app_deger_haritasi.png", 0.6, 1.5, 6.1, 4.9)
    pic(s, FIG / "app_fiyat_endeksi.png", 6.9, 1.5, 6.1, 4.9)
    caption(s, 0.6, 6.45, 6, "Tahmini TL/m² değer haritası ve tıklanan nokta tahmini")
    caption(s, 6.9, 6.45, 6, "Fiyat endeksi (medyan = 100)")

    # 9 Karar destek sistemi
    s = new(prs, "Web Uygulaması: Karar Destek", 9, "Uygulamada fiyat kontrolü, arama, senaryo ve veri yükleme / "
            "yeniden eğitme sayfaları var. Burada canlı demo gösterebilirim.")
    shots = [("app_fiyat_kontrolu.png", "Fiyat kontrolü: Ucuz / Makul / Pahalı"),
             ("app_arama.png", "Bütçe, alan ve imara göre arama"),
             ("app_senaryo.png", "Metro / park / imar senaryosu"),
             ("app_veri_ve_model.png", "CSV yükleme ve yeniden eğitim")]
    for i, (f, c) in enumerate(shots):
        x, y = 0.6 + (i % 2) * 6.3, 1.4 + (i // 2) * 2.8
        pic(s, FIG / f, x, y, 6.0, 2.45)
        caption(s, x, y + 2.42, 6.0, c)

    # 10 Sonuç
    s = new(prs, "Sonuç ve Sınırlılıklar", 10, "Özetle sistem çalışıyor ve konuma dayalı makul bir değer veriyor. "
            "Daha fazla ilan ve gece ışığı gibi ek verilerle doğruluk artırılabilir. Teşekkürler, sorularınızı alabilirim.")
    text(s, 0.6, 1.5, 6, 0.5, "Sonuçlar", 20, ACC, True)
    bullets(s, 0.6, 2.1, 6.0, 4, [
        f"{best} en iyi model (R² {tr(bm['r2'], 2)}, mekânsal CV)",
        "Üniversiteye yakınlık, emsal ve alan en etkili faktörler",
        "Çankaya için 100 m değer ve fiyat endeksi haritası",
        "Herkesin kullanabileceği web karar destek sistemi"], 16)
    text(s, 7.0, 1.5, 6, 0.5, "Sınırlılıklar ve Gelecek", 20, ACC, True)
    bullets(s, 7.0, 2.1, 5.9, 4, [
        "İlan fiyatı ≠ satış fiyatı; 336 ilan sınırlı",
        "VIIRS gece ışığı verisi henüz eklenmedi (GEE betiği hazır)",
        "Yeni ilanlarla model yeniden eğitilebilir",
        "Ek veri: tapu satışları, deprem / zemin bilgisi"], 16)
    text(s, 0.6, 6.1, 12.3, 0.5, "Teşekkürler · Sorular?", 24, NAVY, True)
    text(s, 0.6, 6.6, 12.3, 0.4, "Sonuçlar yalnızca yol göstericidir; lisanslı uzman tarafından yapılmış resmi bir "
         "değerleme değildir.", 11, GREY)

    out = OUT / "BSM419_Sunum_Rukhsar_Sohaily.pptx"
    prs.save(out)
    print(out)


if __name__ == "__main__":
    main()
