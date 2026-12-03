"""
sunum_olustur.py - Sunumu (rapor/sunum.pptx) LaTeX raporuyla aynı içerik ve görünümde üretir
=============================================================================================

Amaç:
    Teknik raporun (rapor/latex/) sonuçlarını ve görünümünü taşıyan, en az 20
    dakikalık Türkçe bir sunum üretmek. Her slaytın konuşmacı notu vardır; notlar
    sunucunun söyleyeceği cümlelerdir ve "[Bölüm: ...]" etiketleriyle konu
    bloklarına ayrılmıştır (grup konuşmayı bu bloklara göre paylaşabilir).

Sayılar elle yazılmaz:
    Tüm deney sayıları raporla aynı kaynaktan, rapor/latex/uretilen/degerler.tex
    dosyasından okunur (latex_tablolari.py üretir). Şekil ve tablo numaraları
    raporun rapor/latex/ana.aux dosyasından alınır. Bu yüzden önce rapor
    derlenmiş olmalıdır:
        powershell -ExecutionPolicy Bypass -File rapor\\latex\\derle.ps1
        python sunum_olustur.py

Görünüm (rapor ve ders notlarıyla aynı):
    16:9, beyaz zemin, lacivert (#1F3B63) başlıklar, tüm metinler Times New Roman,
    kapak dışında her slaytta gri üst bilgi ve "N / toplam" slayt numarası,
    ince lacivert çizgili tablolar. Sunumda ve dosya özelliklerinde tarih yoktur.
"""

import os
import re
import sys

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

import sunum_videolari

SUNUM_YOLU = os.path.join("rapor", "sunum.pptx")
LATEX_KLASORU = os.path.join("rapor", "latex")
DEGERLER_YOLU = os.path.join(LATEX_KLASORU, "uretilen", "degerler.tex")
AUX_YOLU = os.path.join(LATEX_KLASORU, "ana.aux")
SEKILLER = os.path.join(LATEX_KLASORU, "sekiller")

# Slayt boyutu (16:9, inç) ve görünüm
SLAYT_G = 13.333
SLAYT_Y = 7.5
# Renk paleti: ekipteki görsel referans sunumla uyumlu koyu teal + hardal sarısı
TEAL = RGBColor(0x1D, 0x5C, 0x63)          # ana renk: kapak paneli, tablo başlığı, vurgular
KOYU_TEAL = RGBColor(0x16, 0x43, 0x4A)
ALTIN = RGBColor(0xD9, 0xA2, 0x1B)         # ikincil vurgu (kapak, bölüm etiketleri)
TURUNCU = RGBColor(0xE0, 0x7A, 0x3F)       # sayı vurgusu, ikinci veri serisi
KIRMIZI = RGBColor(0xC0, 0x39, 0x2B)       # LOST / başarısız
ACIK_ZEMIN = RGBColor(0xED, 0xF4, 0xF4)    # yan paneller
KART_KENARI = RGBColor(0xC6, 0xDC, 0xDD)   # kart ve tablo çizgileri
LACIVERT = TEAL                            # eski adla kullanılan vurgular (başlık kutuları vb.)
METIN_RENGI = RGBColor(0x23, 0x27, 0x2B)
GRI = RGBColor(0x6B, 0x6F, 0x73)
BEYAZ = RGBColor(0xFF, 0xFF, 0xFF)
YAZI_TIPI = "Segoe UI"                     # Windows'ta standart; macOS'ta PowerPoint benzeriyle değiştirir
UST_BILGI = "Samsun Üniversitesi Elektrik-Elektronik Mühendisliği Görüntü İşleme EEM474"
GRUP_ADI = "EEM474 P5 Proje Grubu"
KONUSMA_HIZI = 115  # dakikada sözcük (Türkçe, sakin sunum hızı); süre tahmini için

UYELER = [("Figen Yılmaz", "231146036"), ("İrem Çakır", "221146004"),
          ("Ceyda Nur Cıplak", "241475065"), ("Gamze Görmüşoğlu", "221146054"),
          ("Dilan Bayrak", "211188046"), ("Erdem Uzal", "221146029")]


# ---------------------------------------------------------------------------
# Raporla ortak kaynaklar: degerler.tex ve ana.aux
# ---------------------------------------------------------------------------

def latex_metne_cevir(deger):
    """degerler.tex'teki LaTeX biçimli değeri düz metne çevirir (0{,}677 -> 0,677)."""
    metin = deger.replace("{,}", ",").replace("$-$", "−").replace("$+$", "+")
    metin = metin.replace("\\times", "×").replace("\\_", "_").replace("\\%", "%")
    metin = metin.replace("\\,", " ").replace("$", "")
    if re.match(r"^-\d", metin):  # matematik kipi için düz "-" yazılmış değerler
        metin = "−" + metin[1:]
    return metin


def degerleri_oku():
    """Raporun \\degerTanimla{anahtar}{değer} satırlarını sözlük olarak okur."""
    if not os.path.exists(DEGERLER_YOLU):
        sys.exit("degerler.tex bulunamadı; önce raporu derleyin (rapor/latex/derle.ps1).")
    degerler = {}
    desen = re.compile(r"^\\degerTanimla\{([^}]*)\}\{(.*)\}\s*$")
    with open(DEGERLER_YOLU, encoding="utf-8") as dosya:
        for satir in dosya:
            eslesme = desen.match(satir)
            if eslesme:
                degerler[eslesme.group(1)] = latex_metne_cevir(eslesme.group(2))
    return degerler


def etiketleri_oku():
    """Raporun şekil/tablo numaralarını ana.aux'tan okur (fig:karsiou -> 8.2)."""
    etiketler = {}
    if os.path.exists(AUX_YOLU):
        with open(AUX_YOLU, encoding="utf-8", errors="ignore") as dosya:
            for eslesme in re.finditer(r"\\newlabel\{((?:fig|tab):[^}]*)\}\{\{([^}]*)\}", dosya.read()):
                etiketler[eslesme.group(1)] = eslesme.group(2)
    return etiketler


# ---------------------------------------------------------------------------
# Biçim yardımcıları
# ---------------------------------------------------------------------------

def yazi_bicimle(run, boyut, kalin=False, renk=METIN_RENGI, italik=False):
    """Bir metin parçasına yazı tipi, boyut ve renk verir."""
    run.font.name = YAZI_TIPI
    run.font.size = Pt(boyut)
    run.font.bold = kalin
    run.font.italic = italik
    run.font.color.rgb = renk


def metin_kutusu(slayt, sol, ust, genislik, yukseklik, satirlar, boyut=20, renk=METIN_RENGI,
                 kalin=False, hiza=PP_ALIGN.LEFT, madde=False, aralik=6, dikey=MSO_ANCHOR.TOP):
    """Metin kutusu ekler.

    satirlar: metin listesi. Bir öğe ("metin", seviye) demeti olabilir (seviye 1 =
    alt madde). Metin içinde **kalın** parçalar kullanılabilir.
    """
    kutu = slayt.shapes.add_textbox(Inches(sol), Inches(ust), Inches(genislik), Inches(yukseklik))
    cerceve = kutu.text_frame
    cerceve.word_wrap = True
    cerceve.vertical_anchor = dikey
    for kenar in ("margin_left", "margin_right"):
        setattr(cerceve, kenar, Inches(0.05))
    for sira, oge in enumerate(satirlar):
        metin, seviye = (oge, 0) if isinstance(oge, str) else oge
        paragraf = cerceve.paragraphs[0] if sira == 0 else cerceve.add_paragraph()
        paragraf.alignment = hiza
        paragraf.space_after = Pt(aralik)
        on_ek = ""
        yazi_boyutu = boyut if seviye == 0 else boyut - 2
        if madde:
            on_ek = "•  " if seviye == 0 else "        –  "
        parcalar = re.split(r"(\*\*[^*]+\*\*)", on_ek + metin)
        for parca in parcalar:
            if not parca:
                continue
            run = paragraf.add_run()
            kalin_parca = parca.startswith("**") and parca.endswith("**")
            run.text = parca[2:-2] if kalin_parca else parca
            yazi_bicimle(run, yazi_boyutu, kalin or kalin_parca, renk)
    return kutu


def baslik_ekle(slayt, baslik):
    """Slayt başlığını sol üste, koyu ve kalın (30 pt) yazar; altında kısa teal vurgu çizgisi."""
    metin_kutusu(slayt, 0.55, 0.3, SLAYT_G - 1.1, 0.8, [baslik], boyut=30, renk=METIN_RENGI,
                 kalin=True, dikey=MSO_ANCHOR.MIDDLE)
    cizgi = slayt.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.1), Inches(0.9),
                                   Inches(0.06))
    cizgi.fill.solid()
    cizgi.fill.fore_color.rgb = ALTIN
    cizgi.line.fill.background()
    cizgi.shadow.inherit = False


def panel_ekle(slayt, sol, ust, genislik, yukseklik, renk=ACIK_ZEMIN):
    """Yan bilgi kutuları için açık teal zeminli dikdörtgen panel."""
    panel = slayt.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(sol), Inches(ust),
                                   Inches(genislik), Inches(yukseklik))
    panel.fill.solid()
    panel.fill.fore_color.rgb = renk
    panel.line.fill.background()
    panel.shadow.inherit = False
    return panel


def zemin_boya(slayt, renk):
    """Slaytın tüm zeminini tek renge boyar (kapak paneli, teşekkür slaytı)."""
    slayt.background.fill.solid()
    slayt.background.fill.fore_color.rgb = renk


def yeni_slayt(sunum, baslik, bolum, notlar):
    """Başlıklı boş bir slayt ekler; konuşmacı notunun başına bölüm etiketi yazılır."""
    slayt = sunum.slides.add_slide(sunum.slide_layouts[6])  # 6 = boş düzen
    if baslik:
        baslik_ekle(slayt, baslik)
    slayt.notes_slide.notes_text_frame.text = f"[Bölüm: {bolum}]\n{notlar.strip()}"
    return slayt


def resim_ekle(slayt, ad, sol, ust, genislik, yukseklik):
    """Raporun şeklini kutuya oranını koruyarak sığdırır ve ortalar."""
    yol = os.path.join(SEKILLER, ad)
    with Image.open(yol) as goruntu:
        g, y = goruntu.size
    olcek = min(genislik / g, yukseklik / y)
    gercek_g, gercek_y = g * olcek, y * olcek
    x = sol + (genislik - gercek_g) / 2
    yy = ust + (yukseklik - gercek_y) / 2
    slayt.shapes.add_picture(yol, Inches(x), Inches(yy), Inches(gercek_g), Inches(gercek_y))
    return x, yy, gercek_g, gercek_y


def sekil_yazisi(slayt, sol, ust, genislik, etiket_no, metin, tur="Şekil", boyut=14):
    """Raporun biçiminde şekil/tablo yazısı: kalın "Şekil 8.2." + normal metin."""
    kutu = slayt.shapes.add_textbox(Inches(sol), Inches(ust), Inches(genislik), Inches(0.5))
    cerceve = kutu.text_frame
    cerceve.word_wrap = True
    paragraf = cerceve.paragraphs[0]
    paragraf.alignment = PP_ALIGN.CENTER
    run = paragraf.add_run()
    run.text = f"{tur} {etiket_no}. " if etiket_no else ""
    yazi_bicimle(run, boyut, kalin=True, renk=TEAL)
    run = paragraf.add_run()
    run.text = metin
    yazi_bicimle(run, boyut, renk=GRI, italik=True)


def _kenar_ekle(hucre, kenarlar, renk="1F3B63", kalinlik_pt=1.0):
    """Tablo hücresine verilen kenarlarda (L, R, T, B) ince çizgi ekler."""
    tc_pr = hucre._tc.get_or_add_tcPr()
    sira = {"L": 0, "R": 1, "T": 2, "B": 3}
    for kenar in sorted(kenarlar, key=lambda k: sira[k], reverse=True):
        ln = tc_pr.makeelement(qn(f"a:ln{kenar}"), {"w": str(int(Pt(kalinlik_pt))), "cap": "flat",
                                                     "cmpd": "sng", "algn": "ctr"})
        dolgu = ln.makeelement(qn("a:solidFill"), {})
        dolgu.append(dolgu.makeelement(qn("a:srgbClr"), {"val": renk}))
        ln.append(dolgu)
        ln.append(ln.makeelement(qn("a:prstDash"), {"val": "solid"}))
        tc_pr.insert(0, ln)


def tablo_ekle(slayt, sol, ust, genislik, basliklar, satirlar, boyut=18, sutunlar=None,
               satir_yuksekligi=0.42, izgara=False, ara_cizgiler=()):
    """Raporun tablolarıyla aynı görünüm: kalın başlık, ince lacivert çizgiler.

    izgara=True: kapaktaki gibi tüm hücreleri lacivert çerçeveli tablo.
    ara_cizgiler: altına ince çizgi çekilecek satır sıraları (gruplar için).
    """
    satir_sayisi, sutun_sayisi = len(satirlar) + 1, len(basliklar)
    cerceve = slayt.shapes.add_table(satir_sayisi, sutun_sayisi, Inches(sol), Inches(ust),
                                     Inches(genislik), Inches(satir_yuksekligi * satir_sayisi))
    tablo = cerceve.table
    tbl = tablo._tbl
    # Hazır tablo stilini kapat: "No Style, No Grid" ve bantlama yok
    tbl_pr = tbl.tblPr
    tbl_pr.set("firstRow", "0")
    tbl_pr.set("bandRow", "0")
    stil = tbl_pr.find(qn("a:tableStyleId"))
    if stil is None:
        stil = tbl_pr.makeelement(qn("a:tableStyleId"), {})
        tbl_pr.append(stil)
    stil.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"

    oranlar = sutunlar or [1] * sutun_sayisi
    for i, oran in enumerate(oranlar):
        tablo.columns[i].width = Inches(genislik * oran / sum(oranlar))
    for satir in tablo.rows:
        satir.height = Inches(satir_yuksekligi)
    # Sayısal sütunlar sağa, metin sütunları sola yaslanır (raporun tablolarındaki gibi)
    sayi_deseni = re.compile(r"^[−+\-]?[\d.,]+$")
    sayisal = [c > 0 and all(sayi_deseni.match(satir[c].strip()) for satir in satirlar)
               for c in range(sutun_sayisi)]

    kenar_rengi = "C6DCDD"  # KART_KENARI
    for r in range(satir_sayisi):
        for c in range(sutun_sayisi):
            hucre = tablo.cell(r, c)
            if r == 0:
                # Başlık satırı: koyu teal zemin, beyaz kalın yazı
                hucre.fill.solid()
                hucre.fill.fore_color.rgb = TEAL
            else:
                hucre.fill.background()
            hucre.margin_left = hucre.margin_right = Inches(0.1)
            hucre.margin_top = hucre.margin_bottom = Inches(0.03)
            hucre.vertical_anchor = MSO_ANCHOR.MIDDLE
            metin = basliklar[c] if r == 0 else satirlar[r - 1][c]
            paragraf = hucre.text_frame.paragraphs[0]
            paragraf.alignment = (PP_ALIGN.RIGHT if sayisal[c] and not izgara else PP_ALIGN.LEFT)
            run = paragraf.add_run()
            run.text = metin
            yazi_bicimle(run, boyut, kalin=(r == 0) or (c == 0 and not izgara),
                         renk=BEYAZ if r == 0 else METIN_RENGI)
            if izgara:
                _kenar_ekle(hucre, "LRTB", renk=kenar_rengi, kalinlik_pt=1.0)
            else:
                kenarlar = "B"
                kalinlik = 0.75
                if r == satir_sayisi - 1 or (r - 1) in ara_cizgiler:
                    kalinlik = 1.5
                _kenar_ekle(hucre, kenarlar, renk="1D5C63" if kalinlik > 1 else kenar_rengi,
                            kalinlik_pt=kalinlik)
    return cerceve


def kutu_ekle(slayt, sol, ust, genislik, yukseklik, metin, boyut=16, kalin=False, zemin=BEYAZ):
    """Şemalar için kart: beyaz zemin, ince açık teal çerçeve; ilk satır teal ve kalın."""
    sekil = slayt.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(sol), Inches(ust),
                                   Inches(genislik), Inches(yukseklik))
    sekil.fill.solid()
    sekil.fill.fore_color.rgb = zemin
    sekil.line.color.rgb = KART_KENARI
    sekil.line.width = Pt(1.5)
    sekil.shadow.inherit = False
    cerceve = sekil.text_frame
    cerceve.word_wrap = True
    cerceve.vertical_anchor = MSO_ANCHOR.MIDDLE
    for sira, satir in enumerate(metin.split("\n")):
        paragraf = cerceve.paragraphs[0] if sira == 0 else cerceve.add_paragraph()
        paragraf.alignment = PP_ALIGN.CENTER
        run = paragraf.add_run()
        run.text = satir
        yazi_bicimle(run, boyut if sira == 0 else boyut - 3, kalin=(sira == 0) or kalin,
                     renk=TEAL if sira == 0 else GRI)
    return sekil


def sayi_karti(slayt, sol, ust, genislik, yukseklik, buyuk, aciklama, renk=TEAL):
    """Büyük sayı vurgulu kart (ör. "≈ 7,9×") ve altında kısa açıklama."""
    kutu_ekle(slayt, sol, ust, genislik, yukseklik, "", boyut=12)
    metin_kutusu(slayt, sol + 0.1, ust + 0.15, genislik - 0.2, yukseklik * 0.5, [buyuk], boyut=40,
                 renk=renk, kalin=True, hiza=PP_ALIGN.CENTER, dikey=MSO_ANCHOR.MIDDLE)
    metin_kutusu(slayt, sol + 0.15, ust + yukseklik * 0.55, genislik - 0.3, yukseklik * 0.42,
                 [aciklama], boyut=18, renk=GRI, hiza=PP_ALIGN.CENTER)


def ok_ekle(slayt, x1, y1, x2, y2):
    """İki nokta arasına gri oklu çizgi çizer."""
    baglanti = slayt.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                          Inches(x2), Inches(y2))
    baglanti.line.color.rgb = GRI
    baglanti.line.width = Pt(1.75)
    ln = baglanti.line._get_or_add_ln()
    ln.append(ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"}))


def ondalik(sayi, basamak=1):
    """Sayıyı Türkçe ondalık virgülle yazar (10.4 -> 10,4)."""
    return f"{sayi:.{basamak}f}".replace(".", ",")


def video_ekle(slayt, video, poster, ust, en_fazla_yukseklik, oran, yazi):
    """Videoyu (poster karesiyle) slayta büyük ve ortalı gömer; altına küçük yazı ekler."""
    genislik = min(SLAYT_G - 1.0, en_fazla_yukseklik * oran)
    yukseklik = genislik / oran
    sol = (SLAYT_G - genislik) / 2
    slayt.shapes.add_movie(video, Inches(sol), Inches(ust), Inches(genislik), Inches(yukseklik),
                           poster_frame_image=poster, mime_type="video/mp4")
    sekil_yazisi(slayt, 0.8, ust + yukseklik + 0.08, SLAYT_G - 1.6, "", yazi, boyut=15)


def video_zamanlari():
    """Konuşmacı notları için olay zamanlarını (saniye) takip CSV'leri ve GT'den hesaplar."""
    import pandas as pd

    def oku(ad):
        return pd.read_csv(os.path.join(sunum_videolari.HAM_KLASOR, ad))

    def gt(video):
        return pd.read_csv(os.path.join("ground_truth", f"{video}_gt.csv"))

    def sn(kare):
        return ondalik(kare / sunum_videolari.FPS)

    z = {}
    t06, g06 = oku("S4_cikis_06_CSRT.csv"), gt("S4_cikis_06")
    sag_kenar = g06["x"] + g06["w"]
    z["06_sure"] = sn(len(t06))
    z["06_donus"] = sn(int(g06.loc[sag_kenar.idxmax(), "frame"]))
    z["06_kayip"] = sn(int(t06[t06["status"] == "LOST"]["frame"].min()))
    bos06 = g06[g06["x"].isna()]["frame"]
    z["06_giris"] = sn(int(g06[(g06["frame"] > bos06.max()) & g06["x"].notna()]["frame"].min()))

    t07k, g07 = oku("S4_cikis_07_KCF.csv"), gt("S4_cikis_07")
    z["07_sure"] = sn(len(t07k))
    z["07_kcf_kayip"] = sn(int(t07k[t07k["status"] == "LOST"]["frame"].min()))
    bos = g07[g07["x"].isna()]["frame"].tolist()
    ilk_grup = [k for k in bos if k < bos[0] + 200]
    ikinci_grup = [k for k in bos if k not in ilk_grup]
    z["07_cikis1"] = sn(ilk_grup[0])
    z["07_giris1"] = sn(int(g07[(g07["frame"] > ilk_grup[-1]) & g07["x"].notna()]["frame"].min()))
    z["07_cikis2"] = sn(ikinci_grup[0])
    return z


def kendi_cekim_kayitlari():
    """veri_seti/kendi_cekimler.csv'den hazırlama bilgilerini slayt için okur."""
    import csv

    kayitlar = []
    with open(os.path.join("veri_seti", "kendi_cekimler.csv"), encoding="utf-8") as dosya:
        for satir in csv.DictReader(dosya):
            ad = os.path.splitext(satir["video"])[0]
            fps = float(satir["ozgun_fps"].split()[0])
            tur = "değişken" if "değişken" in satir["ozgun_fps"] else "sabit"
            kayitlar.append({
                "video": ad, "anahtar": ad.replace("_", ""),
                "ozgun": f"{satir['ozgun_cozunurluk'].replace('x', '×')}, {ondalik(fps, 2)} fps ({tur})",
                "kirpma_s": ondalik(float(satir["kirpma_baslangic_s"])),
                "kare": satir["cikti_kare_sayisi"]})
    return kayitlar


def grafik_ekle(slayt, sol, ust, genislik, yukseklik, kategoriler, degerler_, baslik, renkler,
                bicim="0.00"):
    """Tek serili sütun grafiği (her sütun kendi renginde, değer etiketli)."""
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION

    veri = CategoryChartData()
    veri.categories = kategoriler
    veri.add_series(baslik, degerler_)
    grafik = slayt.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(sol), Inches(ust),
                                    Inches(genislik), Inches(yukseklik), veri).chart
    grafik.has_legend = False
    grafik.has_title = True
    grafik.chart_title.text_frame.text = baslik
    for run in grafik.chart_title.text_frame.paragraphs[0].runs:
        yazi_bicimle(run, 18, kalin=True, renk=METIN_RENGI)
    grafik.font.name = YAZI_TIPI
    grafik.font.size = Pt(14)
    grafik.font.color.rgb = GRI
    grafik.value_axis.has_major_gridlines = True
    grafik.value_axis.major_gridlines.format.line.color.rgb = KART_KENARI
    grafik.value_axis.format.line.fill.background()
    grafik.value_axis.tick_labels.number_format = "0.0" if "." in bicim else "0"
    grafik.value_axis.tick_labels.number_format_is_linked = False
    seri = grafik.plots[0].series[0]
    grafik.plots[0].gap_width = 60
    for i, renk in enumerate(renkler):
        nokta = seri.points[i]
        nokta.format.fill.solid()
        nokta.format.fill.fore_color.rgb = renk
    grafik.plots[0].has_data_labels = True
    etiketler = grafik.plots[0].data_labels
    etiketler.show_value = True
    etiketler.number_format = bicim
    etiketler.number_format_is_linked = False
    etiketler.position = XL_LABEL_POSITION.OUTSIDE_END
    etiketler.font.size = Pt(16)
    etiketler.font.bold = True
    etiketler.font.color.rgb = METIN_RENGI
    return grafik


def app_xml_duzelt(yol, slayt_sayisi, video_sayisi):
    """docProps/app.xml'i sadeleştirir: tarafsız uygulama adı, 16:9, doğru sayılar, tarih yok.

    python-pptx'in boş şablonundan "Microsoft Macintosh PowerPoint" ve "4:3"
    bilgileri kalıyordu; dosya yeniden paketlenerek bu kısım değiştirilir.
    """
    import shutil
    import zipfile

    app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
           'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
           '<TotalTime>0</TotalTime><Application>sunum_olustur.py</Application>'
           '<PresentationFormat>Geniş ekran (16:9)</PresentationFormat>'
           f'<Slides>{slayt_sayisi}</Slides><Notes>{slayt_sayisi}</Notes><HiddenSlides>0</HiddenSlides>'
           f'<MMClips>{video_sayisi}</MMClips><ScaleCrop>false</ScaleCrop>'
           f'<Company>{GRUP_ADI}</Company><LinksUpToDate>false</LinksUpToDate>'
           '<SharedDoc>false</SharedDoc><HyperlinksChanged>false</HyperlinksChanged></Properties>')
    gecici = yol + ".tmp"
    with zipfile.ZipFile(yol) as eski, zipfile.ZipFile(gecici, "w") as yeni:
        for oge in eski.infolist():
            veri = app.encode("utf-8") if oge.filename == "docProps/app.xml" else eski.read(oge.filename)
            sikistirma = zipfile.ZIP_STORED if oge.filename.endswith(".mp4") else zipfile.ZIP_DEFLATED
            bilgi = zipfile.ZipInfo(oge.filename, date_time=(1980, 1, 1, 0, 0, 0))
            bilgi.compress_type = sikistirma
            yeni.writestr(bilgi, veri)
    shutil.move(gecici, yol)


def ust_alt_bilgi_ekle(sunum):
    """Kapak dışındaki slaytlara küçük gri alt bilgi (solda ders, sağda "N / toplam") ekler.

    Son slayt (teşekkürler) koyu teal zeminli olduğu için alt bilgisi açık renkte yazılır.
    """
    toplam = len(sunum.slides)
    for sira, slayt in enumerate(sunum.slides, start=1):
        if sira == 1:
            continue
        renk = KART_KENARI if sira == toplam else GRI
        metin_kutusu(slayt, 0.55, SLAYT_Y - 0.48, 9.5, 0.35, [UST_BILGI], boyut=12, renk=renk)
        metin_kutusu(slayt, SLAYT_G - 2.55, SLAYT_Y - 0.48, 2.0, 0.35, [f"{sira} / {toplam}"],
                     boyut=12, renk=renk, hiza=PP_ALIGN.RIGHT)


def dosya_ozelliklerini_temizle(sunum):
    """Yazar alanını grup adı yapar; oluşturma/değiştirme/yazdırma tarihlerini siler."""
    ozellikler = sunum.core_properties
    ozellikler.author = GRUP_ADI
    ozellikler.last_modified_by = GRUP_ADI
    ozellikler.title = "P5 — Video Tabanlı Kişi/Nesne Takip Modülü"
    ozellikler.subject = "EEM474 Görüntü İşleme Dönem Projesi"
    ozellikler.comments = ""
    ozellikler.revision = 1
    kok = ozellikler._element
    for etiket in ("dcterms:created", "dcterms:modified", "cp:lastPrinted"):
        for oge in kok.findall(qn(etiket)):
            kok.remove(oge)


# ---------------------------------------------------------------------------
# Slaytlar
# ---------------------------------------------------------------------------

def slaytlari_olustur(sunum, d, e):
    """Tüm slaytları sırayla ekler. d: rapor değerleri, e: şekil/tablo numaraları."""

    def s(anahtar):
        return d[anahtar]

    # 1) KAPAK ------------------------------------------------------------------
    slayt = yeni_slayt(sunum, None, "Giriş", f"""
Herkese merhaba. Biz EEM474 Görüntü İşleme dersi kapsamında P5 numaralı projeyi,
yani video tabanlı bir kişi ve nesne takip modülünü hazırladık. Ders sorumlumuz
Dr. Yasin Genç. Grubumuz altı kişiden oluşuyor; isimlerimiz kapaktaki tabloda.
Bu sunumda önce problemi ve sistemi, sonra kullandığımız yöntemleri, ardından
{s('veri/toplam')} videoluk veri setimizde ölçtüğümüz sonuçları anlatacağız.
Raporumuzun ana bölümünü oluşturan filtre incelemesine ayrıca yer vereceğiz ve
sistemin nerede başarısız olduğunu da açıkça göstereceğiz. Arada kısa bir canlı
gösterim yapacağız. Sunum yaklaşık otuz dakika sürecek; sorularınızı en
sona bırakmanızı rica ediyoruz. Şimdi akışa bakalım.
""")
    # Solda koyu teal panel: ders, proje adı, ders sorumlusu
    panel_ekle(slayt, 0, 0, 6.3, SLAYT_Y, renk=TEAL)
    metin_kutusu(slayt, 0.6, 0.85, 5.3, 0.8, ["GÖRÜNTÜ İŞLEME"], boyut=40, renk=BEYAZ, kalin=True)
    metin_kutusu(slayt, 0.6, 1.6, 5.3, 0.6, ["EEM474"], boyut=30, renk=ALTIN, kalin=True)
    metin_kutusu(slayt, 0.6, 2.65, 5.3, 1.4, ["P5 — Video Tabanlı Kişi/Nesne Takip Modülü"],
                 boyut=28, renk=BEYAZ, kalin=True)
    metin_kutusu(slayt, 0.6, 4.1, 5.3, 0.5, ["Dönem Projesi Sunumu"], boyut=20, renk=KART_KENARI)
    metin_kutusu(slayt, 0.6, 5.9, 5.3, 0.5, ["Ders Sorumlusu: Dr. Yasin GENÇ"], boyut=20,
                 renk=ALTIN, kalin=True)
    # Sağda arayüz görüntüsü ve ekip tablosu
    resim_ekle(slayt, "gui_ekran.png", 6.85, 0.45, 5.95, 3.3)
    tablo_ekle(slayt, 7.15, 4.05, 5.35, ["Ad Soyad", "Öğrenci No"],
               [list(uye) for uye in UYELER], boyut=16, sutunlar=[3.1, 2.25],
               satir_yuksekligi=0.4, izgara=True)

    # 2) AKIŞ -------------------------------------------------------------------
    slayt = yeni_slayt(sunum, "Akış", "Giriş", """
Sunumu dört bloğa ayırdık. İlk blokta problemi, hocamızın istediği gereksinimleri
ve sistemin mimarisini anlatacağız. İkinci blokta yöntemlere geçeceğiz:
korelasyon filtresi fikri, CSRT ile KCF'nin kuramda ve OpenCV'de gerçekte ne
yaptığı, hız ve takip kaybının nasıl hesaplandığı ve Kalman ile yeniden tespit.
Bu bloğun sonunda arayüzü ve canlı gösterimi yapacağız. Üçüncü blokta veri
setini, metrikleri ve ana sonuçları göstereceğiz. Dördüncü blok raporun ağırlık
merkezi olan filtreler: önce sistemin içinde zaten bulunan filtreler, sonra
dışarıdan eklediğimiz ön işleme filtreleri ve bunların ölçülen etkisi. En sonda
hata analizi, sınırlılıklar ve sonuçlarla bitireceğiz. Her blok kabaca beş ila
yedi dakika sürüyor.
""")
    metin_kutusu(slayt, 0.9, 1.6, SLAYT_G - 1.8, 5.2, [
        "**1.** Problem, gereksinimler ve sistem mimarisi",
        "**2.** Yöntem: korelasyon filtreleri, CSRT ve KCF, hız ve track-loss, Kalman",
        "**3.** Arayüz ve canlı gösterim",
        "**4.** Veri seti, metrikler ve sonuçlar",
        "**5.** Filtreler: sistemin içindekiler ve ön işleme filtreleri",
        "**6.** Hata analizi, sınırlılıklar, sonuç",
    ], boyut=24, aralik=14)

    # 3) PROBLEM VE AMAÇ --------------------------------------------------------
    slayt = yeni_slayt(sunum, "Problem ve amaç", "Problem ve sistem", """
Görsel nesne takibi, ilk karede konumu verilen bir hedefin sonraki karelerde
otomatik olarak bulunmasıdır. Güvenlik kameraları, spor analizi ve trafik
izleme gibi alanlarda temel bir yapı taşıdır. Hocamızın P5 için istedikleri
şunlardı: kullanıcının seçtiği hedefi CSRT veya KCF ile kare kare izlemek,
hedefin rotasını ve hızını kaydetmek ve takibin kaybedildiği anları tespit
etmek. Biz buna iki şey ekledik: sonuçları ground-truth, yani elle
etiketlenmiş doğru kutularla nicel olarak doğrulamak ve izleyicilerin içindeki
ile dışarıdan eklenen filtrelerin etkisini ölçmek. Bir noktayı baştan
belirtelim: kamerayı kalibre etmediğimiz için hız metre bölü saniye değil,
piksel bölü saniye cinsinden. Aynı gerçek hız, hedef kameraya yakınken daha
büyük bir piksel hızı olarak görünür.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        "**Girdi:** video ve ilk karede fareyle seçilen hedef kutusu (ROI)",
        "**Çıktı:** her karede kutu, merkez, hız ve durum (OK / LOST)",
        "**Gereksinimler:** CSRT / KCF ile takip, rota ve hız kaydı, takip kaybının tespiti",
        "**Eklediklerimiz:** ground-truth ile nicel doğrulama; filtrelerin ölçülen etkisi",
        "Hız **piksel/saniye** cinsindendir (kamera kalibre edilmedi)",
    ], boyut=22, madde=True, aralik=14)

    # 4) SİSTEM MİMARİSİ --------------------------------------------------------
    slayt = yeni_slayt(sunum, "Sistem mimarisi", "Problem ve sistem", """
Yazılımı Python ve OpenCV ile, her biri tek bir işten sorumlu küçük modüller
hâlinde yazdık. Akış soldan sağa: video girişi kareyi okur, isteğe bağlı ön
işleme filtresi uygulanır, tracker modülü CSRT veya KCF ile kutuyu günceller.
Takip oturumu her karede kayıt satırını oluşturur; analiz modülü hızı ve kayıp
olaylarını hesaplar, rapor modülü CSV, grafik ve işlenmiş videoyu yazar.
Kalman modülü yalnızca seçilirse devreye girer. Önemli bir tasarım kararı,
arayüzün, komut satırının ve deney betiklerinin aynı takip oturumu sınıfını
kullanması; böylece arayüzde gördüğünüz ile deneyde ölçtüğümüz aynı kod. Alttaki
satır ortak CSV biçimini gösteriyor: her satır bir kare; LOST satırlarında
sayısal sütunlar boş bırakılıyor. Doğrulama modülü bu CSV'yi ground-truth ile
karşılaştırıyor.
""")
    kutular = [("Video girişi", "video_giris"), ("Ön işleme", "on_isleme (isteğe bağlı)"),
               ("Tracker", "CSRT / KCF"), ("Kayıt ve analiz", "takip_oturumu, analiz"),
               ("Çıktılar", "CSV, grafik, video")]
    genislik, yukseklik, bosluk, ust = 2.15, 1.15, 0.42, 1.85
    sol0 = (SLAYT_G - (5 * genislik + 4 * bosluk)) / 2
    for i, (ad, alt) in enumerate(kutular):
        x = sol0 + i * (genislik + bosluk)
        kutu_ekle(slayt, x, ust, genislik, yukseklik, f"{ad}\n{alt}", boyut=18)
        if i < 4:
            ok_ekle(slayt, x + genislik, ust + yukseklik / 2, x + genislik + bosluk, ust + yukseklik / 2)
    x_tracker = sol0 + 2 * (genislik + bosluk)
    kutu_ekle(slayt, x_tracker, 3.65, genislik, 1.0, "Kalman\nyeniden tespit (seçilirse)", boyut=17)
    ok_ekle(slayt, x_tracker + genislik / 2, 3.65, x_tracker + genislik / 2, ust + yukseklik)
    x_dog = sol0 + 4 * (genislik + bosluk)
    kutu_ekle(slayt, x_dog, 3.65, genislik, 1.0, "Doğrulama\nGT ile karşılaştırma", boyut=17)
    ok_ekle(slayt, x_dog + genislik / 2, ust + yukseklik, x_dog + genislik / 2, 3.65)
    metin_kutusu(slayt, 0.8, 5.0, SLAYT_G - 1.6, 1.8, [
        "**Ortak CSV:** frame, time_s, x, y, w, h, cx, cy, speed_px_s, status",
        "Arayüz, komut satırı ve deneyler aynı takip oturumu sınıfını kullanır",
    ], boyut=20, madde=True, aralik=8)

    # 5) VİDEO GİRİŞİ VE ROI ----------------------------------------------------
    slayt = yeni_slayt(sunum, "Video girişi ve ROI", "Yöntem", f"""
İlk adım videonun açılması. OpenCV'nin VideoCapture sınıfıyla fps, çözünürlük
ve kare sayısını okuyoruz. Zaman ve hız fps'ye bağlı olduğu için fps
okunamazsa güvenli bir varsayılan değer kullanıp kullanıcıyı uyarıyoruz. OTB
dizileri resim dosyası olarak geldiği için fps bilgileri yok; bunları
{s('param/otbfps')} fps kabul ederek videoya çevirdik. Hedef, yani ilgi bölgesi,
arayüzde tuval üzerinde fareyle, komut satırında OpenCV'nin seçim penceresiyle
çiziliyor. Deneylerde ise tekrarlanabilirlik için kutuyu elle çizmedik;
ground-truth'taki ilk dolu kareden aldık. Böylece aynı video her çalıştırmada
aynı başlangıçla izleniyor ve yöntemler adil biçimde karşılaştırılabiliyor.
Bir ipucu: kutu hedeften büyük çizilirse izleyici arka planı da öğrenir ve
erken kayar; bu yüzden kutuyu sıkı çizmek önemli.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        "Video OpenCV VideoCapture ile açılır: fps, çözünürlük, kare sayısı",
        "fps okunamazsa güvenli varsayılan değer ve kullanıcı uyarısı",
        f"OTB dizileri resim dosyasıdır; {s('param/otbfps')} fps kabul edilerek videoya çevrildi",
        "Arayüzde ROI tuval üzerinde fareyle, komut satırında seçim penceresiyle seçilir",
        "Deneylerde ROI elle değil, GT'nin ilk dolu karesinden alınır (tekrarlanabilirlik)",
    ], boyut=22, madde=True, aralik=14)

    # 6) KORELASYON FİLTRESİ FİKRİ ---------------------------------------------
    slayt = yeni_slayt(sunum, "Korelasyon filtresi fikri", "Yöntem", """
İki izleyicimiz de korelasyon filtresi ailesinden. Fikir şu: hedefin çevresinden
kesilen bir parçadan, merkezi hedefin üzerinde olan Gauss biçimli bir yanıt
üretecek bir filtre öğreniyoruz. Yeni karede bu filtreyi arama bölgesine
uyguluyoruz; yanıt haritasının tepe noktası hedefin yeni konumu oluyor.
Hızlı olmasının nedeni evrişim teoremi: uzayda korelasyon, Fourier uzayında
eleman eleman çarpmaya dönüşüyor, bu yüzden çözüm kapalı biçimde ve FFT ile
bulunuyor. Bu ailenin gelişimi kısaca şöyle: MOSSE 2010'da tek kanallı gri ton
ile başladı. KCF, döngüsel kaydırmaların yapısını ve bir çekirdeği kullanarak
doğrusal olmayan bir sınıflandırıcıya genişletti. CSR-DCF ise filtrenin yalnızca
hedef piksellerinden öğrenmesini sağlayan uzamsal güvenilirlik maskesi ve kanal
ağırlıkları ekledi; OpenCV'deki CSRT budur.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 1.9, [
        "Hedef çevresinden kesilen parça → Gauss biçimli istenen yanıt",
        "Yeni karede yanıt haritasının tepe noktası = hedefin yeni konumu",
        "Korelasyon Fourier uzayında eleman eleman çarpmadır → FFT ile kapalı çözüm",
    ], boyut=22, madde=True, aralik=10)
    metin_kutusu(slayt, 0.8, 3.55, SLAYT_G - 1.6, 0.6,
                 ["Ĥ* = (Ŷ ⊙ X̂*) / (X̂ ⊙ X̂* + λ)        (Ĥ: filtrenin Fourier dönüşümü)"],
                 boyut=22, renk=LACIVERT, hiza=PP_ALIGN.CENTER)
    for i, (ad, alt) in enumerate([("MOSSE (2010)", "tek kanal, gri ton"),
                                   ("KCF (2015)", "döngüsel yapı + çekirdek"),
                                   ("CSR-DCF (2017)", "uzamsal güvenilirlik maskesi")]):
        x = 1.3 + i * 3.85
        kutu_ekle(slayt, x, 4.6, 3.0, 1.2, f"{ad}\n{alt}", boyut=20)
        if i < 2:
            ok_ekle(slayt, x + 3.0, 5.2, x + 3.85, 5.2)
    metin_kutusu(slayt, 0.8, 6.0, SLAYT_G - 1.6, 0.5,
                 ["Bolme vd. [2010]; Henriques vd. [2015]; Lukežič vd. [2017, 2018]"],
                 boyut=16, renk=GRI, hiza=PP_ALIGN.CENTER)

    # 7) CSRT VE KCF: KURAM VE OPENCV ------------------------------------------
    slayt = yeni_slayt(sunum, "CSRT ve KCF: kuram ve OpenCV'nin gerçekte yaptığı", "Yöntem", f"""
Burada raporumuzun önemli bulgularından birini anlatmak istiyoruz. Makalelerde
anlatılan ile OpenCV'nin gerçekte yaptığı birebir aynı değil; bunu OpenCV'nin
kaynak kodunu okuyarak doğruladık. KCF makalesi HOG öznitelikleriyle bilinir,
ama OpenCV'deki KCF HOG kullanmıyor: gri ton ve PCA ile iki boyuta sıkıştırılmış
Color Names, yani renk adları öznitelikleri kullanıyor. CSRT ise HOG, Color
Names ve gri tonu birlikte kullanıyor. İkinci önemli fark kayıp kararında. KCF,
yanıt haritasının tepe değeri 0,5 eşiğinin altına
düşerse kayıp bildiriyor ve bu eşik oldukça sıkı. CSRT'de parametrenin adı PSR
eşiği olsa da kod aslında yine tepe değerini 0,035 ile karşılaştırıyor; bu eşik
çok gevşek. Sonuçlarda göreceğimiz davranışların çoğu bu iki eşikten geliyor.
""")
    tablo_ekle(slayt, 0.9, 1.65, SLAYT_G - 1.8, ["", "KCF (OpenCV)", "CSRT (OpenCV)"], [
        ["Öznitelik", "gri ton + Color Names (PCA, 2)", "HOG + Color Names + gri ton"],
        ["Makaledeki fark", "makale HOG kullanır", "kanal ağırlığı sadeleşmiş"],
        ["Arama bölgesi", "hedefin 2 katı", "sabit şablon boyutu (200)"],
        ["Kayıp kararı", "tepe değer < 0,5 (sıkı)", "tepe değer < 0,035 (gevşek)"],
        ["Ölçek", "yok", "ayrı DSST tarzı filtre"],
    ], boyut=19, sutunlar=[2.4, 4.0, 4.0], satir_yuksekligi=0.55)
    metin_kutusu(slayt, 0.9, 5.3, SLAYT_G - 1.8, 1.3, [
        "Ayrıntılar OpenCV opencv_contrib kaynak kodundan okundu [OpenCV, t.y.]",
        "Parametre adı psr_threshold olsa da CSRT tepe değeri karşılaştırır",
    ], boyut=19, madde=True, aralik=6)

    # 7a) YENİ: BİR TAKİP DÖNGÜSÜ ADIM ADIM -----------------------------------
    slayt = yeni_slayt(sunum, "Bir takip döngüsü adım adım", "Yöntem", """
Şimdi bir karede neler olduğunu adım adım izleyelim. Yeni kare geldiğinde
izleyici bütün görüntüye bakmıyor; yalnızca son kutunun çevresindeki arama
bölgesini kesiyor. KCF'de bu bölge hedefin iki katı, CSRT'de sabit bir şablon
boyutuna ölçekleniyor. Bu parçadan öznitelikler çıkarılıyor: KCF'de gri ton ve
renk adları, CSRT'de ek olarak HOG; kenar etkisini azaltmak için Hann penceresi
uygulanıyor. Sonra öğrenilmiş filtreyle korelasyon Fourier uzayında, yani FFT ile
hesaplanıyor. Ortaya çıkan yanıt haritasının tepe noktası hedefin yeni yeri.
Son adım karar: tepe değeri eşiği aşıyorsa kutu bu konuma taşınıyor ve kare OK
yazılıyor; aşmıyorsa kare LOST oluyor ve model güncellenmiyor. Başarılı karede
model bir öğrenme oranıyla güncelleniyor; kayıptan sonraki ilk kutu ayrıca
sıçrama denetiminden geçiyor.
""")
    adimlar = [("1. Kare", "yeni kare okunur"),
               ("2. Arama bölgesi", "son kutunun çevresi"),
               ("3. Öznitelik", "gri ton, renk adları (CSRT: + HOG), Hann penceresi"),
               ("4. Korelasyon", "FFT ile Fourier uzayında"),
               ("5. Yanıt tepesi", "en yüksek değer ve konumu"),
               ("6. Karar", "tepe ≥ eşik → OK, değilse LOST")]
    kart_g, bosluk = 1.88, 0.2
    for i, (ad, alt) in enumerate(adimlar):
        x = 0.6 + i * (kart_g + bosluk)
        kutu_ekle(slayt, x, 1.55, kart_g, 2.05, f"{ad}\n{alt}", boyut=18)
        if i < len(adimlar) - 1:
            ok_ekle(slayt, x + kart_g, 2.575, x + kart_g + bosluk, 2.575)
    panel_ekle(slayt, 0.6, 3.95, 5.95, 2.75)
    metin_kutusu(slayt, 0.8, 4.05, 5.6, 0.5, ["OK ise"], boyut=20, renk=TEAL, kalin=True)
    metin_kutusu(slayt, 0.8, 4.6, 5.6, 2.0, [
        "Kutu tepe konumuna taşınır; merkez, hız ve rota güncellenir",
        "Model öğrenme oranıyla güncellenir (KCF: 0,075)",
    ], boyut=18, madde=True, aralik=8)
    panel_ekle(slayt, 6.85, 3.95, 5.95, 2.75)
    metin_kutusu(slayt, 7.05, 4.05, 5.6, 0.5, ["LOST ise"], boyut=20, renk=KIRMIZI, kalin=True)
    metin_kutusu(slayt, 7.05, 4.6, 5.6, 2.0, [
        "Sayısal sütunlar boş yazılır, model güncellenmez",
        "Eşik: KCF 0,5 (sıkı), CSRT 0,035 (gevşek)",
        "Kalman açıksa tahmin ve şablonla yeniden tespit",
    ], boyut=18, madde=True, aralik=8)

    # 8) ROTA, HIZ, TRACK-LOSS, SIÇRAMA ----------------------------------------
    slayt = yeni_slayt(sunum, "Rota, hız, takip kaybı ve sıçrama denetimi", "Yöntem", f"""
Her karede kutunun merkezini, genişliğin ve yüksekliğin yarısını ekleyerek
buluyoruz. Hız, ardışık iki başarılı karedeki merkezler arasındaki mesafenin
aradaki süreye bölünmesi. Sağdaki örnek raporumuzdaki Örnek 4.1: {s('hesap/video')}
videosunda CSRT'nin {s('hesap/onceki')}. ve {s('hesap/kare')}. kareleri. Merkez
{s('hesap/mesafe')} piksel yer değiştirmiş; video {s('hesap/fps')} fps olduğu için
bunu {s('hesap/fps')} ile çarpınca {s('hesap/hiz')} piksel/saniye çıkıyor ve bu,
CSV'deki değerle aynı. Kayıptan sonraki ilk karede hızı bilerek boş bırakıyoruz;
yoksa kayıp boyunca biriken yer değiştirme tek kareye yazılıp sahte bir hız
üretirdi. Bir de sıçrama denetimi ekledik: OpenCV CSRT hedefi kaybettikten sonra
sol üst köşede sahte bir kutu döndürebiliyor. Bu yüzden kayıptan sonraki ilk
kutu, son geçerli kutunun büyük kenarının {s('param/sicrama')} katından uzaktaysa
reddediliyor.
""")
    metin_kutusu(slayt, 0.7, 1.6, 6.4, 5.3, [
        "Merkez: (x + w/2, y + h/2)",
        "Hız: ardışık iki OK kare arası mesafe / süre",
        "Kayıptan sonraki ilk karede hız boş bırakılır",
        "LOST: izleyici başarısız, kutu geçersiz veya tamamen kadraj dışı",
        f"Sıçrama denetimi: kayıp sonrası kutu, son kutunun büyük kenarının {s('param/sicrama')} katından uzaksa reddedilir",
    ], boyut=20, madde=True, aralik=12)
    panel_ekle(slayt, 7.2, 1.45, 5.65, 5.15)
    metin_kutusu(slayt, 7.4, 1.6, 5.3, 0.5, ["Örnek 4.1: ardışık iki kareden hız"], boyut=20,
                 renk=LACIVERT, kalin=True)
    metin_kutusu(slayt, 7.4, 2.2, 5.3, 4.6, [
        f"{s('hesap/video')}, CSRT, kare {s('hesap/onceki')} → {s('hesap/kare')}",
        f"Merkez: ({s('hesap/ocx')}; {s('hesap/ocy')}) → ({s('hesap/tcxcsv')}; {s('hesap/tcycsv')})",
        f"Δx = {s('hesap/hdx')},  Δy = {s('hesap/hdy')} piksel",
        f"Mesafe = √(({s('hesap/hdx')})² + ({s('hesap/hdy')})²) = {s('hesap/mesafe')} px",
        f"v = {s('hesap/mesafe')} × {s('hesap/fps')} = **{s('hesap/hiz')} piksel/s**",
        f"CSV'deki speed_px_s: {s('hesap/hizcsv')}",
    ], boyut=20, aralik=10)

    # 9) KALMAN VE YENİDEN TESPİT ----------------------------------------------
    slayt = yeni_slayt(sunum, "Kalman tahmini ve yeniden tespit", "Yöntem", f"""
İsteğe bağlı olarak, varsayılanı kapalı, bir Kalman filtresi ekledik. Durum
vektörü merkezin konumu ve hızı; model sabit hız modeli. İzleyici başarılıyken
Kalman filtresi izleyicinin verdiği merkezle düzeltiliyor. Hedef kaybolunca
tahmin edilen konum {s('param/tahminpenceresi')} kare boyunca ekranda gösteriliyor.
Aynı anda ilk karede kesilen hedef şablonu, tahmin edilen konumun çevresinde
normalize çapraz korelasyonla aranıyor ve kayıp süresi uzadıkça arama bölgesi
büyüyor. Eşleşme skoru {s('param/eslesmeesik')} eşiğini aşarsa izleyici o konumda
yeniden başlatılıyor. Burada dürüst ölçüm ilkemizi vurgulamak istiyoruz: Kalman
ile tahmin edilen kareleri CSV'ye yine LOST olarak yazıyoruz, çünkü tahmin bir
ölçüm değil. Yani Kalman'ın getirdiği iyileşme yalnızca gerçekten yeniden
bulunan karelerden geliyor. Birazdan göreceğiz ki bu yeniden tespit bazen
yanlış yere kilitleniyor.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        "Durum: merkez konumu ve hızı (sabit hız modeli); izleyici başarılıyken düzeltilir",
        f"Kayıpta tahmin edilen konum {s('param/tahminpenceresi')} kare gösterilir",
        "İlk karedeki şablon, tahminin çevresinde normalize çapraz korelasyonla aranır",
        f"Skor > {s('param/eslesmeesik')} → izleyici bulunan konumda yeniden başlatılır",
        "**Dürüst ölçüm:** tahmin edilen kareler CSV'ye yine LOST yazılır",
    ], boyut=22, madde=True, aralik=14)

    # 10) ARAYÜZ ---------------------------------------------------------------
    slayt = yeni_slayt(sunum, "Arayüz", "Arayüz ve gösterim", """
Bu, Tkinter ile yazdığımız arayüz. Solda video ve üzerine çizilen kutu ile
rota görünüyor. Sağ panelde tracker seçimi, ön işleme filtresi açılır listesi
ve Kalman seçeneği var; takip sırasında kare numarası, zaman, merkez, hız ve
takip durumu canlı olarak güncelleniyor. Hedef, tuval üzerinde fareyle
seçiliyor. Takip sırasında arayüzün donmaması için kareleri bir döngüyle değil,
Tkinter'in after fonksiyonuyla zamanlayarak işliyoruz. Takip bittiğinde CSV'yi,
grafikleri ve işlenmiş videoyu aynı arayüzden kaydedebiliyoruz. Ön işleme
filtresi listesinde varsayılan değer "yok"; ana deneylerimizde de hiçbir filtre
kullanmadık. Filtreyi yalnızca etkisini ölçmek için ayrı bir deneyde açtık;
bunu filtreler bölümünde anlatacağız.
""")
    x, y, g, h = resim_ekle(slayt, "gui_ekran.png", 1.2, 1.5, SLAYT_G - 2.4, 5.0)
    sekil_yazisi(slayt, 1.0, y + h + 0.05, SLAYT_G - 2.0, e.get("fig:gui", ""),
                 "Tkinter arayüzü: solda video ve rota, sağda takip bilgileri ve ön işleme seçimi")

    # 11) CANLI GÖSTERİM -------------------------------------------------------
    slayt = yeni_slayt(sunum, "Canlı gösterim", "Arayüz ve gösterim", f"""
Şimdi kısa bir canlı gösterim yapacağız. Önce normal bir videoda CSRT ile
takibi göstereceğiz. Sonra kendi çektiğimiz S4_cikis_07 videosunu açacağız:
burada kişi kadrajdan çıkıyor. CSRT, hedef kadraj dışındayken bile takip
başarılı demeye devam ediyor; aynı videoyu KCF ile açınca KCF'nin doğru biçimde
takip kaybedildi dediğini göreceksiniz. Üçüncü adımda ön işleme filtresi
listesinden bir filtre seçeceğiz. Son olarak bir kapanma videosunda Kalman'ı
açıp kapatarak yeniden tespitin nasıl çalıştığını göstereceğiz. Canlı gösterimde
bir sorun olursa aynı adımların önceden kaydedilmiş videolarını oynatacağız;
bunlar ciktilar klasöründe demo_yedek altında hazır. Gösterim yaklaşık dört
dakika sürecek.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        "**1.** Normal takip: S1_normal_04, CSRT",
        "**2.** Kadrajdan çıkma: S4_cikis_07 — CSRT \"başarılı\" demeyi sürdürür, KCF kaybı bildirir",
        "**3.** Ön işleme filtresi açılır listesi: S1_normal_05, CSRT + CLAHE",
        "**4.** Kalman ve yeniden tespit: S3_kapanma_01, KCF ile Kalman kapalı / açık",
        "Yedek: önce sonraki iki slayttaki gömülü videolar, sonra ciktilar/demo_yedek/ (DEMO_PLANI.md)",
    ], boyut=22, aralik=16)

    # 11a) GÖMÜLÜ VİDEO: S4_cikis_06, CSRT -----------------------------------
    z = video_zamanlari()
    slayt = yeni_slayt(sunum, "Sistem çalışırken: kendi çekimimiz (S4_cikis_06, CSRT)",
                       "Arayüz ve gösterim", f"""
Bu video sistemimizin komut satırı modunda ürettiği işlenmiş video; kendi
çekimimiz S4_cikis_06 üzerinde CSRT çalışıyor. Video {z['06_sure']} saniye sürüyor.
Sol üstte kare numarası, zaman, piksel bölü saniye cinsinden hız ve takip durumu
yazıyor; yeşil kutu hedef, mavi çizgi rota. Videoyu başlatın. İlk saniyelerde
kişi sağa yürüyor ve CSRT onu iyi izliyor. Yaklaşık {z['06_donus']} s'de
kişi sağ kenarda geri dönüyor; buradan sonra kutunun hedef hâlâ görünürken
yavaş yavaş kaydığına dikkat edin. Yaklaşık {z['06_kayip']} s'de kişi sol
kenardan çıkarken CSRT kayıp bildiriyor ve çerçeve kırmızıya dönüyor. Kişi
{z['06_giris']} s civarında aynı kenardan geri giriyor, ama CSRT onu bir
daha bulamıyor; bu videoda Kalman'lı yeniden tespit de tetiklenmedi. Yani bu
video hem sistemin çalıştığını hem de kayıptan sonra toparlanamamayı gösteriyor.
""")
    sure, vg, vy, _ = sunum_videolari.video_bilgisi(sunum_videolari.VIDEO_06)
    video_ekle(slayt, sunum_videolari.VIDEO_06, sunum_videolari.POSTER_06, 1.45, 5.0, vg / vy,
               f"S4_cikis_06, CSRT ({ondalik(sure)} s). Yeşil: takip kutusu, mavi: rota; sol üstte kare, "
               "zaman, hız ve durum")

    # 11b) GÖMÜLÜ VİDEO: S4_cikis_07, CSRT ve KCF yan yana -------------------
    slayt = yeni_slayt(sunum, "Kadrajdan çıkan hedef: CSRT ve KCF (S4_cikis_07)",
                       "Arayüz ve gösterim", f"""
Bu videoda kendi çekimimiz S4_cikis_07'yi aynı karelerle yan yana gösteriyoruz:
solda CSRT, sağda KCF. Video {z['07_sure']} saniye sürüyor. Slaytta oynatmadan önce
görünen kare, kişinin kadraj dışında olduğu bir an: solda CSRT hâlâ "Takip
başarılı" diyor, sağda KCF "Takip kaybedildi" diyor. Videoyu başlatın.
Yaklaşık {z['07_kcf_kayip']} s'de, kişi sağ kenara yaklaşırken KCF kaybı
bildiriyor. {z['07_cikis1']} s'de kişi kadrajdan tamamen çıkıyor; CSRT'nin
yeşil kutusunun boş zemin ve ağaçlar üzerinde kaldığını ve durumun yeşil
kaldığını gösterin. Kişi {z['07_giris1']} s civarında geri giriyor ve
{z['07_cikis2']} s'de bu kez sol kenardan yeniden çıkıyor; CSRT yine
"başarılı" demeyi sürdürüyor. Buradaki ders: track-loss'a göre CSRT kusursuz
görünüyor, ama hedefin görünmediği karelerin hepsinde yanlış yeri izliyor; KCF
ise kaybı dürüstçe bildiriyor.
""")
    sure, vg, vy, _ = sunum_videolari.video_bilgisi(sunum_videolari.VIDEO_07)
    video_ekle(slayt, sunum_videolari.VIDEO_07, sunum_videolari.POSTER_07, 1.6, 4.4, vg / vy,
               f"S4_cikis_07 ({ondalik(sure)} s): solda CSRT, sağda KCF, aynı kareler. Başlangıç görüntüsü: "
               f"kişi kadraj dışında (kare {sunum_videolari.poster_karesi_07() + 1})")

    # 12) VERİ SETİ ------------------------------------------------------------
    senaryo_satirlari = []
    senaryo_adlari = {"S1": "Normal hareket", "S2": "Hızlı hareket", "S3": "Kısa süreli kapanma",
                      "S4": "Kadrajdan çıkıp geri girme", "S5": "Kamera hareketi / düşük ışık"}
    for kod, ad in senaryo_adlari.items():
        senaryo_satirlari.append([f"{kod}: {ad}", s(f"veri/{kod}")])
    senaryo_satirlari.append(["Toplam", s("veri/toplam")])
    slayt = yeni_slayt(sunum, "Veri seti", "Veri ve sonuçlar", f"""
Veri setimiz beş senaryodan oluşuyor: normal hareket, hızlı hareket, kısa süreli
kapanma, kadrajdan çıkıp geri girme ve kamera hareketi ile düşük ışık. Toplam
{s('veri/toplam')} video var: {s('veri/sentetik')} sentetik video, OTB-100 veri
setinden {s('veri/otb')} dizi ve {s('veri/kendi')} kendi çekimimiz. Sentetik
videoları kendimiz ürettik; nesnenin konumu betik tarafından belirlendiği için
ground-truth'ları kesin. OTB dizilerini nitelik etiketlerine göre seçtik:
örneğin S2 için hızlı hareket, S3 için kapanma etiketli diziler. OTB'nin resmî
sayfası artık erişilemediği için özgün zip dosyalarını resmî sayfanın Internet
Archive kopyasından indirdik. Toplam {s('veri/karetoplam')} kare ve
{s('veri/gtkare')} ground-truth satırı var; bunların {s('veri/gtbos')} tanesi
hedefin görünmediği boş satırlar. Bu boş satırlar yanlış takibi ölçmek için
önemli.
""")
    tablo_ekle(slayt, 0.8, 1.7, 6.2, ["Senaryo", "Video"], senaryo_satirlari, boyut=20,
               sutunlar=[4.6, 1.2], satir_yuksekligi=0.5, ara_cizgiler=(4,))
    metin_kutusu(slayt, 7.4, 1.7, 5.3, 5.0, [
        f"{s('veri/sentetik')} sentetik video (kesin GT)",
        f"{s('veri/otb')} OTB-100 dizisi, nitelik etiketlerine göre seçildi [Wu vd., 2015]",
        f"{s('veri/kendi')} kendi çekimimiz (yalnızca S4)",
        f"{s('veri/karetoplam')} kare, {s('veri/gtkare')} GT satırı, {s('veri/gtbos')} boş GT (hedef görünmüyor)",
    ], boyut=20, madde=True, aralik=14)

    # 13) KENDİ ÇEKİMLERİMİZ ---------------------------------------------------
    slayt = yeni_slayt(sunum, "Kendi çekimlerimiz", "Veri ve sonuçlar", f"""
S4 senaryosu için iki video kendimiz çektik; toplam süreleri
{s('veri/kendisure')} saniye. Videoları bir iPhone telefonla, grup dışından iki
kişiyi çekerek kaydettik: biri bir oturma odasında, diğeri ağaçlı bir avluda.
Telefon elde tutuldu, tripod kullanmadık; bu yüzden iki videoda da hafif bir
kamera sarsıntısı var ve bunu sınırlılıklarda belirtiyoruz. Ham videoları
değiştirmeden sakladık ve bir betikle hazırladık: hedef ilk karede tamamen
görünsün diye baştaki kısmı kırptık ve videoları sabit 30 fps'ye çevirdik.
Kaynaklardan biri değişken kare hızlı olduğu için kareleri numaraya göre değil,
zaman damgasına göre seçtik; böylece zamanlama ve hız ölçümü bozulmadı.
Ground-truth'u her on karede bir elle çizdik ve görsel incelemeden sonra üç
etiketi düzelttik; düzeltmeler depoda kayıtlı.
""")
    metin_kutusu(slayt, 0.7, 1.6, 6.3, 5.3, [
        "iPhone ile, grup dışından iki kişi; iç mekân ve dış mekân",
        "Elde çekim (tripod yok): hafif kamera sarsıntısı",
        "Baştaki boş kısım kırpıldı; sabit 30 fps'ye zaman damgasına göre çevrildi",
        "GT her 10 karede bir elle çizildi; 3 etiket düzeltildi",
        f"Hedefin görünmediği GT karesi: S4_cikis_07'de {s('gt/S4cikis07/bos')}",
    ], boyut=20, madde=True, aralik=12)
    x, y, g, h = resim_ekle(slayt, "S4_basarili.png", 7.3, 1.7, 5.4, 4.2)
    sekil_yazisi(slayt, 7.2, y + h + 0.05, 5.6, "",
                 f"S4_cikis_06, CSRT, kare {s('ornek/S4/iyikare')}. Yeşil: GT, kırmızı: takip")

    # 13a) YENİ: KENDİ VİDEOLARIMIZI HAZIRLAMA VE ETİKETLEME -------------------
    kayitlar = kendi_cekim_kayitlari()
    slayt = yeni_slayt(sunum, "Kendi videolarımızı hazırlama ve etiketleme", "Veri ve sonuçlar", f"""
Kendi videolarımızı deneye hazırlamak için tek bir betik yazdık; ham dosyalara
hiç dokunmuyor ve aynı videoları bayt bayt yeniden üretebiliyor. Önce baştaki
boş kısmı kırptık ki hedef ilk karede tamamen görünsün, çünkü izleyici ilk
karede başlatılıyor. Sonra videoları sabit 30 fps'ye çevirdik. Tablodaki ikinci
video telefonda değişken kare hızıyla kaydedilmişti; bu yüzden kareleri numaraya
göre değil zaman damgasına göre seçtik, yoksa zaman ve hız ölçümü bozulurdu.
Ground-truth'u kendi yazdığımız etiketleme aracıyla her on karede bir elle
çizdik: S4_cikis_06'da {s('gt/S4cikis06/etiket')}, S4_cikis_07'de
{s('gt/S4cikis07/etiket')} etiket. Hedefin görünmediği karelere boş etiket
verdik; yanlış takibi bu boş etiketler sayesinde ölçebiliyoruz. Son olarak bütün
etiketleri görsel olarak kontrol edip üç tanesini düzelttik.
""")
    adimlar = [("Ham video", "iPhone, elde çekim"),
               ("Kırpma", "hedef ilk karede tam görünsün"),
               ("Sabit 30 fps", "zaman damgasına göre kare seçimi"),
               ("GT etiketleme", "her 10 karede bir, elle"),
               ("Görsel kontrol", "3 etiket düzeltildi")]
    kart_g, bosluk = 2.25, 0.24
    for i, (ad, alt) in enumerate(adimlar):
        x = 0.6 + i * (kart_g + bosluk)
        kutu_ekle(slayt, x, 1.55, kart_g, 1.55, f"{ad}\n{alt}", boyut=18)
        if i < len(adimlar) - 1:
            ok_ekle(slayt, x + kart_g, 2.325, x + kart_g + bosluk, 2.325)
    tablo_ekle(slayt, 0.6, 3.55, SLAYT_G - 1.2,
               ["Video", "Özgün kayıt", "Kırpılan baş", "Çıktı kare", "GT etiketi", "Boş GT"],
               [[k["video"], k["ozgun"], f"{k['kirpma_s']} s", k["kare"],
                 s(f"gt/{k['anahtar']}/etiket"), s(f"gt/{k['anahtar']}/bos")] for k in kayitlar],
               boyut=18, sutunlar=[2.2, 3.6, 1.8, 1.6, 1.6, 1.4], satir_yuksekligi=0.55)
    metin_kutusu(slayt, 0.6, 5.45, SLAYT_G - 1.2, 1.2, [
        "Ham videolar değiştirilmez; betik iki videoyu bayt bayt aynı yeniden üretir",
        "Boş GT etiketleri yanlış takibi ölçmeyi mümkün kılar; düzeltmeler depoda kayıtlı",
    ], boyut=18, madde=True, aralik=6)

    # 14) METRİKLER ------------------------------------------------------------
    slayt = yeni_slayt(sunum, "Metrikler", "Veri ve sonuçlar", f"""
Başarımı ölçmek için şu metrikleri kullandık. IoU, yani kesişimin birleşime
oranı: izleyici kutusu ile doğru kutunun ne kadar örtüştüğünü gösteriyor.
Sağdaki örnek raporun Örnek 7.1'i: {s('hesap/video')} videosunun
{s('hesap/kare')}. karesinde kesişim {s('hesap/kesisim')}, birleşim
{s('hesap/birlesim')} piksel kare; IoU {s('hesap/iou')}, merkez hatası
{s('hesap/merkez')} piksel. Başarı oranı IoU'su {s('param/iouesik')} ve üzeri
olan karelerin oranı; hassasiyet merkez hatası {s('param/merkezesik')} pikselin
altında kalan karelerin oranı. Track-loss, LOST karelerin yüzdesi. Yanlış takip,
hedef görünmezken izleyicinin başarılı dediği kareler. Kayma metriğini sonradan
ekledik: filtre deneyinde track-loss azalırken IoU'nun değişmediğini gördük;
izleyici başarılı diyordu ama kutu hedefte değildi. Kayma, başarılı denen ama
IoU'su {s('param/kaymaesik')}'nin altında kalan karelerin yüzdesi.
""")
    metin_kutusu(slayt, 0.7, 1.6, 6.6, 5.3, [
        "**IoU** = |A ∩ B| / |A ∪ B|;  **merkez hatası** e (px)",
        f"**Başarı:** IoU ≥ {s('param/iouesik')};  **hassasiyet:** e ≤ {s('param/merkezesik')} px",
        "**Track-loss:** LOST karelerin yüzdesi",
        "**Yanlış takip:** GT boşken (hedef yok) takip OK",
        f"**Kayma:** takip OK ama IoU < {s('param/kaymaesik')} (sessiz başarısızlık)",
    ], boyut=20, madde=True, aralik=12)
    panel_ekle(slayt, 7.45, 1.45, 5.45, 5.15)
    metin_kutusu(slayt, 7.6, 1.6, 5.2, 0.5, ["Örnek 7.1: bir karede IoU"], boyut=20,
                 renk=LACIVERT, kalin=True)
    metin_kutusu(slayt, 7.6, 2.2, 5.2, 4.6, [
        f"{s('hesap/video')}, kare {s('hesap/kare')}",
        f"GT B = ({s('hesap/gtx')}, {s('hesap/gty')}, {s('hesap/gtw')}, {s('hesap/gth')})",
        f"CSRT A = ({s('hesap/tx')}, {s('hesap/ty')}, {s('hesap/tw')}, {s('hesap/th')})",
        f"|A∩B| = {s('hesap/kesw')} × {s('hesap/kesh')} = {s('hesap/kesisim')}",
        f"|A∪B| = {s('hesap/talan')} + {s('hesap/gtalan')} − {s('hesap/kesisim')} = {s('hesap/birlesim')}",
        f"IoU = **{s('hesap/iou')}**,  e = **{s('hesap/merkez')} px**",
    ], boyut=19, aralik=8)

    # 15) ANA SONUÇLAR ---------------------------------------------------------
    yontemler = [("CSRT", "CSRT"), ("CSRT+Kalman", "CSRTK"), ("KCF", "KCF"), ("KCF+Kalman", "KCFK")]
    satirlar = [[ad, s(f"ana/{k}/iou"), s(f"ana/{k}/auc"), s(f"ana/{k}/loss"), s(f"ana/{k}/kayma"),
                 s(f"ana/{k}/fps")] for ad, k in yontemler]
    slayt = yeni_slayt(sunum, "Ana sonuçlar", "Veri ve sonuçlar", f"""
Bu tablo {s('veri/toplam')} videonun ortalaması. Doğrulukta en iyi yöntem
CSRT artı Kalman: ortalama IoU {s('ana/CSRTK/iou')}, AUC {s('ana/CSRTK/auc')}.
Onu CSRT, KCF artı Kalman ve KCF izliyor; KCF'nin ortalama IoU'su yalnızca
{s('ana/KCF/iou')}. Hızda sıralama tersine dönüyor: KCF saniyede ortalama
{s('ana/KCF/fps')} kare işliyor, CSRT ise {s('ana/CSRT/fps')}; yani KCF yaklaşık
{s('ana/hizorani')} kat hızlı. Bu fark tasarımdan geliyor: KCF tek bir
regresyonu FFT ile kapalı biçimde çözüyor, CSRT ise segmentasyon, ADMM
yinelemeleri ve ayrı bir ölçek filtresi çalıştırıyor. Kalman, track-loss'u
belirgin biçimde azaltıyor: CSRT'de yüzde {s('ana/CSRT/loss')}'dan yüzde
{s('ana/CSRTK/loss')}'ye. Ama bedeli var: kayma yüzdesi artıyor, çünkü yeniden
tespit bazı videolarda izleyiciyi yanlış yerde başlatıyor. Hızlar tek bir
çalıştırmada ölçüldü; ayrı çalıştırmalar arasında medyan yüzde
{s('hiz/farkmedyan')} fark var.
""")
    tablo_ekle(slayt, 1.2, 1.8, SLAYT_G - 2.4,
               ["Yöntem", "IoU", "AUC", "Track-loss %", "Kayma %", "kare/s"], satirlar,
               boyut=22, sutunlar=[3.0, 1.5, 1.5, 2.2, 2.0, 1.7], satir_yuksekligi=0.62)
    sekil_yazisi(slayt, 1.0, 1.25, SLAYT_G - 2.0, e.get("tab:anagenel", ""),
                 f"Ana deney: {s('veri/toplam')} videonun ortalaması (Kalman'ın etkisi dahil)", tur="Tablo")
    metin_kutusu(slayt, 1.2, 5.2, SLAYT_G - 2.4, 1.5, [
        f"Doğrulukta CSRT+Kalman en iyi; KCF ortalamada yaklaşık {s('ana/hizorani')} kat hızlı",
        "Kalman track-loss'u azaltır, ama kayma yüzdesini artırır",
    ], boyut=20, madde=True, aralik=8)

    # 16) SENARYO BAZINDA ------------------------------------------------------
    slayt = yeni_slayt(sunum, "Senaryo bazında sonuçlar", "Veri ve sonuçlar", f"""
Senaryolara baktığımızda en zor senaryo kadrajdan çıkıp geri girme, yani S4:
CSRT'nin ortalama IoU'su S4'te {s('senaryo/S4/CSRT/iou')}, S5'te ise
{s('senaryo/S5/CSRT/iou')}. CSRT hızlı harekette bile yüksek doğruluk korurken
({s('senaryo/S2/CSRT/iou')}), KCF'nin S2 başarımı çok düşük
({s('senaryo/S2/KCF/iou')}). Bunun nedeni arama bölgesi: KCF hedefin yalnızca
iki katı büyüklükte bir bölgede arıyor, hızlı hareket eden hedef bu bölgenin
dışına çıkıyor. Kalman'ın en büyük katkısı kapanma ve kadrajdan çıkma
senaryolarında: CSRT'de S3'te {s('senaryo/S3/CSRT/iou')}'dan
{s('senaryo/S3/CSRTK/iou')}'ye çıkıyor. Sağdaki başarı eğrisi, IoU eşiği
değiştikçe başarılı kare oranını gösteriyor; eğrinin altındaki alan tablodaki
AUC değeri. CSRT ve CSRT artı Kalman eğrileri her eşikte KCF'nin üzerinde.
""")
    x, y, g, h = resim_ekle(slayt, "karsilastirma_iou.png", 0.4, 1.5, 6.4, 4.8)
    sekil_yazisi(slayt, 0.4, y + h + 0.05, 6.4, e.get("fig:karsiou", ""), "Senaryolara göre ortalama IoU")
    x, y, g, h = resim_ekle(slayt, "basari_egrisi.png", 6.9, 1.5, 6.0, 4.8)
    sekil_yazisi(slayt, 6.9, y + h + 0.05, 6.0, e.get("fig:egriler", "") + "(a)" if e.get("fig:egriler") else "",
                 "Başarı eğrisi (AUC ile)")

    # 17) KCF EŞİK DENEYİ ------------------------------------------------------
    satirlar = [[esik, s(f"esik/{k}/iou"), s(f"esik/{k}/loss"), s(f"esik/{k}/yanlis"), s(f"esik/{k}/kayma")]
                for esik, k in (("0,5", "05"), ("0,3", "03"), ("0,0", "00"))]
    slayt = yeni_slayt(sunum, "KCF kayıp eşiği deneyi", "Veri ve sonuçlar", f"""
KCF'nin kolay videolarda bile sık kayıp bildirmesi bizi şüphelendirdi; önce
bir veri hatası olabilir diye OTB'nin özgün JPEG kareleriyle denedik, sonuç
aynıydı. Neden, KCF'nin kayıp eşiği: yanıtın tepe değeri eşiğin altına düşünce
izleyici başarısız sonucunu döndürüyor; OpenCV'de bu eşiğin varsayılanı 0,5. Eşiği değiştirerek bütün videoları
yeniden çalıştırdık. Eşik 0,5'ten 0'a inince ortalama IoU {s('esik/05/iou')}'ten
{s('esik/00/iou')}'a çıkıyor ve track-loss yüzde {s('esik/05/loss')}'den yüzde
{s('esik/00/loss')}'a iniyor. Ama eşik sıfırken izleyici hiç kayıp
bildirmediği için yanlış takip ortaya çıkıyor: video başına
{s('esik/00/yanlis')} kare, kayma da yüzde {s('esik/00/kayma')}. Yani burada bir
ödünleşim var: "kaybettim" demek ile yanlış yeri takip etmek arasında. Ana
deneyde tarafsız olmak için OpenCV'nin varsayılan değerini kullandık.
""")
    tablo_ekle(slayt, 0.6, 1.75, 6.6, ["Eşik", "IoU", "Kayıp %", "Yanlış", "Kayma %"], satirlar,
               boyut=20, sutunlar=[1.0, 1.2, 1.5, 1.3, 1.6], satir_yuksekligi=0.5)
    sekil_yazisi(slayt, 0.6, 1.25, 6.6, e.get("tab:kcfesik", ""),
                 "KCF eşik deneyi, Kalman kapalı (Yanlış: kare/video)", tur="Tablo")
    metin_kutusu(slayt, 7.6, 1.75, 5.3, 2.2, [
        "Eşik düşer → IoU artar, track-loss azalır",
        "Eşik 0 → yanlış takip ve kayma ortaya çıkar",
        "Ödünleşim: kayıp bildirmek ↔ yanlış yeri izlemek",
    ], boyut=20, madde=True, aralik=8)
    x, y, g, h = resim_ekle(slayt, "kcf_esik.png", 0.6, 3.95, SLAYT_G - 1.2, 2.55)
    sekil_yazisi(slayt, 0.6, y + h + 0.0, SLAYT_G - 1.2, e.get("fig:kcfesik", ""), "Eşiğin metriklere etkisi")

    # 17a) YENİ: ÖDÜNLEŞİMLER --------------------------------------------------
    def sayiya(anahtar):
        return float(s(anahtar).replace("−", "-").replace(",", "."))

    slayt = yeni_slayt(sunum, "Ödünleşimler: doğruluk ve hız, kayıp ve yanlış yer", "Veri ve sonuçlar", f"""
Sonuçları iki ödünleşimle özetleyebiliriz. Birincisi doğruluk ile hız. Soldaki
grafik ortalama IoU'yu, ortadaki işlem hızını gösteriyor. CSRT artı Kalman en
doğru yöntem, ama KCF ortalamada yaklaşık {s('ana/hizorani')} kat hızlı. Yani
"en iyi izleyici" sorusunun cevabı uygulamaya bağlı: doğruluk önemliyse CSRT,
işlem gücü çok kısıtlıysa ve hedef küçükse KCF. İkinci ödünleşim daha ince:
kaybı bildirmek ile yanlış yeri izlemek arasında. KCF'nin eşiği sıkı: varsayılan
eşikte track-loss yüzde {s('esik/05/loss')}, ama hiç yanlış takip yok. Eşiği
sıfıra indirince track-loss yüzde {s('esik/00/loss')}'a iniyor, ama video başına
{s('esik/00/yanlis')} kare yanlış takip ortaya çıkıyor. CSRT'nin gevşek eşiği de
aynı bedeli kendi çekimimizde ödüyor: track-loss sıfır, ama hedefin görünmediği
karelerin hepsinde "OK". Kayıp oranı tek başına iyi bir ölçüt değil.
""")
    yontem_adlari = ["CSRT", "CSRT+K", "KCF", "KCF+K"]
    renkler = [TEAL, KOYU_TEAL, TURUNCU, ALTIN]
    grafik_ekle(slayt, 0.5, 1.4, 4.3, 3.25, yontem_adlari,
                [sayiya(f"ana/{k}/iou") for k in ("CSRT", "CSRTK", "KCF", "KCFK")],
                "Ortalama IoU", renkler, bicim="0.000")
    grafik_ekle(slayt, 4.9, 1.4, 4.3, 3.25, yontem_adlari,
                [sayiya(f"ana/{k}/fps") for k in ("CSRT", "CSRTK", "KCF", "KCFK")],
                "İşlem hızı (kare/s)", renkler, bicim="0")
    sayi_karti(slayt, 9.45, 1.5, 3.35, 3.05, f"≈ {s('ana/hizorani')}×",
               "KCF, CSRT'den ortalamada bu kadar hızlı", renk=TURUNCU)
    panel_ekle(slayt, 0.6, 4.85, SLAYT_G - 1.2, 1.85)
    metin_kutusu(slayt, 0.8, 4.92, SLAYT_G - 1.6, 0.5, ["Kayıp bildirmek ↔ yanlış yeri izlemek"],
                 boyut=20, renk=TEAL, kalin=True)
    metin_kutusu(slayt, 0.8, 5.42, SLAYT_G - 1.6, 1.3, [
        f"KCF eşik 0,5: track-loss %{s('esik/05/loss')}, yanlış takip {s('esik/05/yanlis')}  →  "
        f"eşik 0: track-loss %{s('esik/00/loss')}, yanlış takip {s('esik/00/yanlis')} kare/video",
        f"CSRT, S4_cikis_07: track-loss %{s('video/S4cikis07/CSRT/loss')}, ama hedefin görünmediği "
        f"{s('gt/S4cikis07/bos')} GT karesinin {s('video/S4cikis07/CSRT/yanliskare')}'inde \"OK\"",
    ], boyut=18, madde=True, aralik=6)

    # 18) FİLTRELER A ----------------------------------------------------------
    slayt = yeni_slayt(sunum, "Filtreler A: sistemin içindeki filtreler", "Filtreler", f"""
Şimdi raporumuzun ana bölümüne geliyoruz: filtreler. İlk önemli nokta, biz hiç
ön işleme eklemesek bile izleyicilerin içinde birçok filtre zaten çalışıyor.
Hann, yani kosinüs penceresi, parçanın kenarlarını sıfıra yaklaştırıyor; bu
sayede Fourier dönüşümünün kenar süreksizliğinden doğan sahte yüksek
frekansları bastırıyor. İstenen yanıt Gauss biçimli; bu, hedef konumunda bir
alçak geçiren yumuşatma gibi davranıyor ve küçük kaymalara tolerans sağlıyor.
Korelasyonun kendisi Fourier uzayında çarpma olarak yapılıyor. CSRT'nin HOG
öznitelikleri türev filtrelerinden geliyor; türev filtresi yüksek geçirendir,
sabit bölgeleri bastırıp kenarı ve dokuyu vurguluyor. Yeniden tespitteki
normalize çapraz korelasyon, parlaklık ve kontrast değişimine dayanıklı bir
şablon eşleştirmesi. Son olarak Kalman filtresi görüntüye değil zamana
uygulanan bir filtre: ölçüm dizisini yumuşatıyor.
""")
    tablo_ekle(slayt, 0.9, 1.6, SLAYT_G - 1.8, ["Filtre", "Nerede", "Türü / işlevi"], [
        ["Hann (kosinüs) penceresi", "KCF, CSRT", "kenar süreksizliğini bastırır"],
        ["Gauss biçimli hedef", "KCF, CSRT", "yumuşak hedef, kayma toleransı"],
        ["Fourier uzayında korelasyon", "KCF, CSRT", "çarpma ile hızlı eşleştirme"],
        ["HOG gradyanları", "CSRT", "türev: yüksek geçiren"],
        ["Normalize çapraz korelasyon", "yeniden tespit", "parlaklıktan bağımsız eşleşme"],
        ["Kalman filtresi", "konum tahmini", "zamansal yumuşatma"],
    ], boyut=19, sutunlar=[4.0, 2.6, 4.5], satir_yuksekligi=0.56)
    metin_kutusu(slayt, 0.9, 5.75, SLAYT_G - 1.8, 0.8, [
        "Ana deneyde hiçbir ön işleme filtresi kullanılmadı; yukarıdakiler izleyicinin kendi parçasıdır",
    ], boyut=19, renk=LACIVERT, kalin=True)

    # 19) FİLTRELER B ----------------------------------------------------------
    slayt = yeni_slayt(sunum, "Filtreler B: ön işleme filtreleri", "Filtreler", f"""
Dışarıdan beş ön işleme filtresi denedik. Gauss bulanıklaştırma ve medyan
alçak geçiren davranış gösteriyor; medyan doğrusal değil. Bilateral filtre
kenarları koruyarak düz bölgeleri yumuşatıyor. Keskinleştirme, yani unsharp
mask, yüksek frekansları vurguluyor; CLAHE ise yerel kontrastı artıran
doğrusal olmayan bir işlem. Soldaki şekil çekirdekleri ve frekans yanıtlarını
gösteriyor. Raporda bunu bir örnekle hesapladık: {s('param/gausscekirdek')}
boyutlu, sigması {s('param/gausssigma')} olan Gauss filtresi, piksel başına 0,25
devir frekansında bileşenin genliğini {s('hesap/Hceyrek')} ile çarpıyor, yani
yaklaşık üçte birine indiriyor. Aynı frekansta unsharp mask yanıtı
{s('hesap/Uceyrek')}; bileşeni yaklaşık 1,7 kat güçlendiriyor. Sağdaki şekil
gerçek karelerde ölçülen etkiyi gösteriyor: filtre sonrası ve öncesi spektrum
oranı; birin altı bastırma, üstü vurgu demek.
""")
    tablo_ekle(slayt, 0.6, 1.55, 5.6, ["Filtre", "Türü"], [
        ["Gauss", "alçak geçiren"],
        ["Medyan", "doğrusal olmayan, AG"],
        ["Bilateral", "kenar koruyan"],
        ["Keskinleştirme", "yüksek frekans vurgusu"],
        ["CLAHE", "yerel kontrast"],
    ], boyut=18, sutunlar=[2.3, 3.3], satir_yuksekligi=0.45)
    metin_kutusu(slayt, 0.6, 4.4, 5.6, 2.3, [
        f"Gauss: G(0,25) = {s('hesap/Hceyrek')}",
        f"Unsharp mask: H(0,25) = {s('hesap/Uceyrek')}",
        f"Nyquist'te: G = {s('hesap/Hyarim')}, H = {s('hesap/Uyarim')}",
    ], boyut=19, madde=True, aralik=6)
    x, y, g, h = resim_ekle(slayt, "cekirdekler.png", 6.4, 1.5, 6.6, 2.35)
    sekil_yazisi(slayt, 6.4, y + h, 6.6, e.get("fig:cekirdek", ""), "Çekirdekler ve frekans yanıtı", boyut=13)
    x, y, g, h = resim_ekle(slayt, "spektrum_orani.png", 6.4, 4.25, 6.6, 2.3)
    sekil_yazisi(slayt, 6.4, y + h, 6.6, e.get("fig:spektrum", ""), "Ölçülen spektrum oranı", boyut=13)

    # 19a) YENİ: FREKANS UZAYINDA SEZGİ ----------------------------------------
    slayt = yeni_slayt(sunum, "Frekans uzayında sezgi: alçak ve yüksek geçiren", "Filtreler", f"""
Filtrelerin etkisini frekans uzayında görmek, sonuçları anlamayı kolaylaştırıyor.
Her iki şekilde de satırlar üç farklı kare: normal bir OTB karesi, karanlık bir
kare ve gürültülü sentetik kare. Sütunlar sırayla filtre öncesi ve sonrası
görüntü ile bunların log genlik spektrumları; spektrumun merkezi düşük, kenarları
yüksek frekanslar. Soldaki Gauss filtresi alçak geçiren: sonrası spektrumunda
kenarlar kararıyor, yani ince doku ve kenar bilgisi siliniyor. Raporda
hesapladığımız gibi 0,25 devir/piksel frekansında genlik {s('hesap/Hceyrek')} ile
çarpılıyor. Sağdaki keskinleştirme ise tersini yapıyor: yüksek frekanslar
güçleniyor, aynı frekansta kazanç {s('hesap/Uceyrek')}; ama gürültü ve sıkıştırma
kırıntıları da güçleniyor. CSRT'nin HOG öznitelikleri tam bu yüksek frekans
bilgisine dayandığı için bulanıklaştırma CSRT'nin isabetini düşürdü.
""")
    for i, (ad, baslik_, etiket) in enumerate([
            ("gauss_ornekler.png", "Gauss (alçak geçiren): yüksek frekanslar bastırılır", "fig:gaussornek"),
            ("keskin_ornekler.png", "Keskinleştirme (yüksek frekans vurgusu)", "fig:keskinornek")]):
        x0 = 0.5 + i * 6.25
        x, y, g, h = resim_ekle(slayt, ad, x0, 1.35, 6.05, 4.25)
        sekil_yazisi(slayt, x0, y + h + 0.02, 6.05, e.get(etiket, ""), baslik_, boyut=14)
    metin_kutusu(slayt, 0.6, 6.15, SLAYT_G - 1.2, 0.5, [
        f"Spektrum: merkez düşük, kenarlar yüksek frekans  ·  "
        f"G(0,25) = {s('hesap/Hceyrek')},  H(0,25) = {s('hesap/Uceyrek')}"],
        boyut=18, renk=METIN_RENGI, hiza=PP_ALIGN.CENTER)

    # 20) FİLTRE SONUÇLARI VE TARAMA -------------------------------------------
    filtre_adlari = [("gauss", "Gauss"), ("medyan", "Medyan"), ("bilateral", "Bilateral"),
                     ("keskinlestirme", "Keskinleştirme"), ("clahe", "CLAHE")]
    satirlar = [[ad, s(f"filtre/CSRT/{f}/fark"), s(f"filtre/KCF/{f}/fark"), s(f"sure640/{f}")]
                for f, ad in filtre_adlari]
    slayt = yeni_slayt(sunum, "Filtre sonuçları ve parametre taraması", "Filtreler", f"""
Sonuç açık: hiçbir ön işleme filtresi tutarlı bir iyileşme sağlamadı. Tablodaki
değerler filtresiz duruma göre ortalama IoU farkı; hepsi küçük ve videolar
arasındaki farkın yanında önemsiz. Alçak geçiren filtreler ve keskinleştirme
CSRT'ye zarar verdi. Örneğin Gauss ile, yalnızca takibin başarılı olduğu
karelerdeki IoU {s('filtre/CSRT/yok/okiou')}'dan {s('filtre/CSRT/gauss/okiou')}'e
düştü; yani kutu daha az isabetli yerleşiyor. Bunun nedeni CSRT'nin HOG
gradyanlarına dayanması: bulanıklaştırma tam da bu yüksek frekans bilgisini
siliyor. KCF filtrelere neredeyse duyarsız. CLAHE'nin ortalaması pozitif, ama
birkaç videodan geliyor ve ayara çok duyarlı: parametre taramasında kırpma
sınırı 4'te CSRT farkı {s('tarama/CSRT/clahe40/fark')}. Ayrıca CLAHE bir videoda
kaybı önlemedi, gizledi; bunu hata analizinde göstereceğiz. Bu yüzden
varsayılanı "yok" bıraktık.
""")
    tablo_ekle(slayt, 0.6, 1.8, 6.4, ["Filtre", "CSRT", "KCF", "ms/kare"], satirlar,
               boyut=20, sutunlar=[2.3, 1.4, 1.4, 1.3], satir_yuksekligi=0.52)
    sekil_yazisi(slayt, 0.6, 1.25, 6.4, e.get("tab:filtregenel", ""),
                 "Filtresize göre IoU farkı; 640×480 karede süre", tur="Tablo")
    metin_kutusu(slayt, 0.6, 5.1, 6.4, 1.7, [
        "Hiçbir filtre tutarlı iyileşme sağlamadı",
        "Bulanıklaştırma CSRT'nin isabetini düşürdü (HOG)",
        "Varsayılan: ön işleme yok",
    ], boyut=19, madde=True, aralik=6)
    x, y, g, h = resim_ekle(slayt, "iou_parametre.png", 7.2, 1.7, 5.8, 4.2)
    sekil_yazisi(slayt, 7.2, y + h + 0.05, 5.8, e.get("fig:tarama", ""),
                 "Parametre taraması: Gauss σ ve CLAHE kırpma sınırı")

    # 20a) YENİ: SENARYOLARA GÖRE BAŞARILI VE BAŞARISIZ ÖRNEK KARELER ---------
    slayt = yeni_slayt(sunum, "Senaryolara göre başarılı ve başarısız örnek kareler", "Hata analizi", f"""
Hata analizine geçmeden önce her senaryodan bir başarılı ve bir başarısız kareye
bakalım; bu kareleri betik, Kalman'sız koşulardan otomatik seçti. Üst sırada
başarılı kareler var: yeşil ground-truth kutusu ile kırmızı takip kutusu üst
üste. Alt sırada başarısız kareler; altlarında hata türü yazıyor. S1'de
{s('ornek/S1/kotuvideo')} videosunda KCF, kişinin pozu değişince erken kayıp
bildiriyor. S2'de hızlı hareket eden yüzde KCF yine erken kaybediyor. S3'te
hedef direğin arkasında tamamen kapanmışken CSRT'nin kutusu direğin kenarında
kalıyor; bu bir kayma örneği. S4'teki başarısız kare kendi çekimimizden: kişi
kadraj dışında, ama CSRT izlemeye devam ediyor; bunu birazdan ayrıntılı
göstereceğiz. S5'te karanlık sahnede KCF kayıp bildiriyor. Genel örüntü: KCF
kaybı söylüyor, CSRT'nin hataları sessiz.
""")
    senaryo_kisa = {"S1": "S1 Normal", "S2": "S2 Hızlı", "S3": "S3 Kapanma", "S4": "S4 Kadraj dışı",
                    "S5": "S5 Kamera/ışık"}
    sutun_g = 2.38
    metin_kutusu(slayt, 0.6, 1.3, SLAYT_G - 1.2, 0.45,
                 ["Üst sıra: başarılı kare  ·  alt sıra: başarısız kare  ·  yeşil: GT, kırmızı: takip"],
                 boyut=18, renk=GRI)
    for i, kod in enumerate(senaryo_kisa):
        x0 = 0.6 + i * (sutun_g + 0.07)
        metin_kutusu(slayt, x0, 1.78, sutun_g, 0.4, [senaryo_kisa[kod]], boyut=18, renk=TEAL,
                     kalin=True, hiza=PP_ALIGN.CENTER)
        resim_ekle(slayt, f"{kod}_basarili.png", x0, 2.22, sutun_g, 1.95)
        resim_ekle(slayt, f"{kod}_basarisiz.png", x0, 4.25, sutun_g, 1.95)
        metin_kutusu(slayt, x0, 6.22, sutun_g, 0.45, [s(f"ornek/{kod}/kotutur")], boyut=18,
                     renk=KIRMIZI, kalin=True, hiza=PP_ALIGN.CENTER)

    # 21) HATA ANALİZİ: S4_cikis_07 --------------------------------------------
    slayt = yeni_slayt(sunum, "Hata analizi: kadraj dışındaki hedef", "Hata analizi", f"""
En öğretici başarısızlık kendi çekimimiz S4_cikis_07'de. Bu karede, kare
{s('ornek/S4/kotukare')}'de, kişi kadrajın dışında; ground-truth boş. Buna rağmen
CSRT boş bir zemin ve ağaç bölgesini takip etmeye devam ediyor. Hedefin
görünmediği {s('gt/S4cikis07/bos')} ground-truth karesinin
{s('video/S4cikis07/CSRT/yanliskare')} tanesinde CSRT başarılı demiş; track-loss
yüzde {s('video/S4cikis07/CSRT/loss')}. Yani tablolara yalnızca track-loss
olarak baksaydık CSRT'yi kusursuz sanırdık. KCF aynı videoda hedef kadraj
dışındayken doğru biçimde kayıp bildirdi; yanlış takip
{s('video/S4cikis07/KCF/yanliskare')} kare. Neden? CSRT'nin kayıp eşiği çok
gevşek ve dokulu bir arka plan bu eşiği kolayca aşıyor. Elde çekimden gelen
hafif sarsıntı da arka plana hareket ekleyerek katkıda bulunmuş olabilir; bunu
ölçmedik. KCF'nin eşiğini sıfıra indirdiğimizde KCF de bu videoda
{s('esikvideo/S4cikis07/00/yanlis')} karede yanlış takip yapıyor.
""")
    x, y, g, h = resim_ekle(slayt, "S4_basarisiz.png", 0.4, 1.5, 6.9, 5.0)
    sekil_yazisi(slayt, 0.4, y + h + 0.05, 6.9, e.get("fig:ornekS4", "") + "(b)" if e.get("fig:ornekS4") else "",
                 f"S4_cikis_07, CSRT, kare {s('ornek/S4/kotukare')}: hedef kadraj dışında")
    metin_kutusu(slayt, 7.6, 1.6, 5.3, 5.2, [
        f"Hedefin görünmediği {s('gt/S4cikis07/bos')} karenin {s('video/S4cikis07/CSRT/yanliskare')}'inde CSRT \"OK\"",
        f"CSRT track-loss %{s('video/S4cikis07/CSRT/loss')} — yanıltıcı",
        f"KCF kaybı doğru bildirir (yanlış takip {s('video/S4cikis07/KCF/yanliskare')})",
        "Neden: CSRT'nin gevşek kayıp eşiği + dokulu arka plan",
        "Elde çekim sarsıntısı olası etken (ölçülmedi)",
    ], boyut=19, madde=True, aralik=10)

    # 22) SESSİZ BAŞARISIZLIKLAR -----------------------------------------------
    slayt = yeni_slayt(sunum, "Sessiz başarısızlıklar: CLAHE ve yeniden tespit", "Hata analizi", f"""
Kayma metriği iki sessiz başarısızlık kaynağını daha ortaya çıkardı. Birincisi
ön işleme: Twinnings videosunda CSRT artı CLAHE ile track-loss yüzde
{s('video/S1normal05/CSRT/loss')}'dan yüzde {s('fvideo/S1normal05/CSRT/clahe/loss')}'a
düştü; ilk bakışta harika görünüyor. Ama kayma yüzde
{s('fvideo/S1normal05/CSRT/clahe/kayma')}'e çıktı. Yani CLAHE kaybı önlemedi,
izleyicinin kaybı fark etmesini engelledi. İkincisi Kalman tabanlı yeniden
tespit: sabit bir şablonla normalize çapraz korelasyon, benzer görünümlü bir
arka plan bölgesinde eşiği aşabiliyor ve izleyici yanlış yerde yeniden
başlıyor. Örneğin Biker videosunda kayma CSRT artı Kalman ile yüzde
{s('video/S4cikis04/CSRTK/kayma')}, KCF artı Kalman ile yüzde
{s('video/S4cikis04/KCFK/kayma')}. Genel örüntü şu: KCF genellikle gürültülü
başarısız oluyor, yani kaybı söylüyor; CSRT'nin başarısızlıklarının önemli bir
kısmı ise ancak ground-truth ile fark edilebiliyor.
""")
    tablo_ekle(slayt, 1.0, 1.8, SLAYT_G - 2.0, ["Durum", "Track-loss %", "Kayma %"], [
        ["Twinnings, CSRT (filtresiz)", s("video/S1normal05/CSRT/loss"), s("video/S1normal05/CSRT/kayma")],
        ["Twinnings, CSRT + CLAHE", s("fvideo/S1normal05/CSRT/clahe/loss"),
         s("fvideo/S1normal05/CSRT/clahe/kayma")],
        ["Biker, CSRT + Kalman", s("video/S4cikis04/CSRTK/loss"), s("video/S4cikis04/CSRTK/kayma")],
        ["Biker, KCF + Kalman", s("video/S4cikis04/KCFK/loss"), s("video/S4cikis04/KCFK/kayma")],
    ], boyut=21, sutunlar=[5.4, 2.3, 2.3], satir_yuksekligi=0.6, ara_cizgiler=(1,))
    metin_kutusu(slayt, 1.0, 5.0, SLAYT_G - 2.0, 1.7, [
        "Track-loss'un azalması her zaman iyileşme değildir: kayıp gizlenebilir",
        "KCF \"gürültülü\" başarısız olur; CSRT'nin hataları çoğu zaman yalnızca GT ile görülür",
    ], boyut=20, madde=True, aralik=8)

    # 23) SINIRLILIKLAR --------------------------------------------------------
    slayt = yeni_slayt(sunum, "Sınırlılıklar", "Sonuç", f"""
Çalışmamızın sınırlılıklarını açıkça söylemek istiyoruz. Veri seti küçük:
senaryo başına beş video, S4'te yedi; istatistiksel anlamlılık testi yapmadık
ve tek bir videodaki büyük değişim senaryo ortalamasını belirleyebiliyor.
Kendi çekimlerimiz yalnızca S4'te ve yalnızca iki video; üstelik elde, tripod
olmadan çekildi ve sarsıntının etkisini ölçmedik. İşlem hızı ölçümleri tek
seferlik; aynı ayar ayrı çalıştırmalarda medyan yüzde {s('hiz/farkmedyan')}
fark gösterdi. OTB videolarında fps bilinmiyor, 30 kabul ettik; hız da
kalibrasyon olmadığı için piksel bölü saniye ve hedefin kameraya uzaklığına
bağlı. Yeniden tespit sabit bir şablona dayanıyor, ölçek ve görünüm değişimine
dayanıklı değil. Son olarak, sonuçlar OpenCV 5.0'ın CSRT ve KCF uygulamalarına
özgü; örneğin HOG kullanan başka bir KCF uygulamasında filtre etkileri farklı
olabilir.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        "Küçük veri seti: senaryo başına 5 video (S4'te 7); anlamlılık testi yok",
        "Kendi çekimler yalnızca S4'te, 2 video; elde çekim, sarsıntı etkisi ölçülmedi",
        f"İşlem hızı tek seferlik ölçüm (ayrı çalıştırmalar arası medyan %{s('hiz/farkmedyan')} fark)",
        "OTB'de fps bilinmiyor; hız kalibrasyonsuz (piksel/s)",
        "Yeniden tespit sabit şablona dayanır",
        "Sonuçlar OpenCV 5.0 CSRT/KCF uygulamalarına özgüdür",
    ], boyut=21, madde=True, aralik=12)

    # 24) SONUÇ VE ÖNERİLER ----------------------------------------------------
    slayt = yeni_slayt(sunum, "Sonuç ve öneriler", "Sonuç", f"""
Özetleyelim. Doğrulukta CSRT, KCF'den belirgin biçimde üstün; KCF ise ortalamada
yaklaşık {s('ana/hizorani')} kat hızlı, ama yüksek çözünürlüklü ve büyük hedefli
kendi videolarımızda bu üstünlük kayboldu. KCF'nin düşük başarımının ana nedeni
varsayılan kayıp eşiği. Kalman ve yeniden tespit track-loss'u azaltıp ortalama
IoU'yu artırıyor, ama bazı videolarda yanlış yere kilitleniyor. Hiçbir ön
işleme filtresi tutarlı bir iyileşme sağlamadı. Önerimiz şu: doğruluk önemliyse
CSRT artı Kalman, ama CSRT'nin başarılı kararına ek bir doğrulama olmadan
güvenilmemeli. Bu projeden çıkardığımız temel ders, tek bir sayıya bakmanın
yanıltıcı olduğu: track-loss'u azaltan her değişiklik iyileşme değil, bazen
kaybın gizlenmesi. Gelecekte PSR gibi daha güvenilir bir kayıp ölçütü, derin
öğrenme tabanlı yeniden tespit ve daha büyük bir veri seti öneriyoruz.
""")
    metin_kutusu(slayt, 0.8, 1.6, SLAYT_G - 1.6, 5.3, [
        f"CSRT doğrulukta üstün (IoU {s('ana/CSRT/iou')} / {s('ana/KCF/iou')}); KCF ~{s('ana/hizorani')} kat hızlı",
        "KCF'nin düşük başarımı varsayılan kayıp eşiğinden kaynaklanıyor",
        "Kalman track-loss'u azaltır; bazen yanlış yere kilitlenir",
        "Hiçbir ön işleme filtresi tutarlı iyileşme sağlamadı",
        "Öneri: CSRT+Kalman, ama \"OK\" kararı ek doğrulama ister",
        "Gelecek: PSR tabanlı kayıp ölçütü, derin öğrenme ile yeniden tespit, daha büyük veri",
    ], boyut=21, madde=True, aralik=12)

    # 25) KAYNAKLAR ------------------------------------------------------------
    slayt = yeni_slayt(sunum, "Kaynaklar", "Sonuç", """
Burada raporumuzda kullandığımız temel kaynakları raporla aynı yazar-yıl
biçiminde listeledik. MOSSE için Bolme ve arkadaşları, KCF için Henriques ve
arkadaşları, CSR-DCF yani CSRT için Lukežič ve arkadaşları, renk adları için
Danelljan ve arkadaşları ile van de Weijer ve arkadaşları, HOG için Dalal ve
Triggs, değerlendirme için Wu ve arkadaşlarının OTB çalışmaları. Filtreler için
Gonzalez ve Woods'un ders kitabı, Tomasi ve Manduchi'nin bilateral filtresi ve
Zuiderveld'in CLAHE çalışması; Kalman filtresi için Kalman'ın özgün makalesi.
OpenCV'nin gerçek davranışını ise opencv_contrib kaynak kodundan okuduk. Tam
liste ve DOI bilgileri raporun Kaynaklar bölümünde var.
""")
    metin_kutusu(slayt, 0.8, 1.55, SLAYT_G - 1.6, 5.4, [
        "Bolme vd. [2010] — MOSSE, CVPR",
        "Henriques vd. [2012, 2015] — CSK / KCF, ECCV, IEEE TPAMI",
        "Lukežič vd. [2017, 2018] — CSR-DCF (CSRT), CVPR, IJCV",
        "Danelljan vd. [2014a, 2014b]; van de Weijer vd. [2009] — DSST, Color Names",
        "Dalal ve Triggs [2005] — HOG;  Wu vd. [2013, 2015] — OTB",
        "Kalman [1960];  Lewis [1995] — NCC;  Tomasi ve Manduchi [1998] — bilateral",
        "Zuiderveld [1994] — CLAHE;  Gonzalez ve Woods [2018];  OpenCV [t.y.]",
    ], boyut=19, madde=True, aralik=8)

    # 26) TEŞEKKÜRLER ----------------------------------------------------------
    slayt = yeni_slayt(sunum, None, "Sonuç", """
Dinlediğiniz için teşekkür ederiz. Kodumuz, deney betiklerimiz ve raporumuz
proje deposunda; bütün sonuçlar bu betiklerle yeniden üretilebiliyor. Raporda
her sayı deney çıktılarından otomatik olarak alınıyor, elle yazılmıyor.
Sorularınızı almaktan memnuniyet duyarız. Özellikle CSRT ile KCF arasındaki
seçim, filtrelerin neden işe yaramadığı ya da kendi çekimlerimizdeki yanlış
takip hakkında sorularınız varsa ayrıntılı açıklayabiliriz.
""")
    zemin_boya(slayt, TEAL)
    metin_kutusu(slayt, 0.5, 2.5, SLAYT_G - 1.0, 1.0, ["Teşekkürler"], boyut=54, renk=BEYAZ,
                 kalin=True, hiza=PP_ALIGN.CENTER)
    metin_kutusu(slayt, 0.5, 3.65, SLAYT_G - 1.0, 0.8, ["Sorularınız?"], boyut=30, renk=ALTIN,
                 hiza=PP_ALIGN.CENTER)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def notlarin_suresi(sunum):
    """Konuşmacı notlarının sözcük sayısından konuşma süresini (dakika) tahmin eder."""
    sozcukler = []
    for slayt in sunum.slides:
        metin = slayt.notes_slide.notes_text_frame.text
        metin = re.sub(r"\[Bölüm:[^\]]*\]", "", metin)
        sozcukler.append(len(metin.split()))
    return sozcukler, sum(sozcukler) / KONUSMA_HIZI


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    degerler = degerleri_oku()
    etiketler = etiketleri_oku()
    sunum_videolari.videolari_hazirla()  # yoksa üretir; yeniden üretmek: sunum_videolari.py --yenile

    sunum = Presentation()
    sunum.slide_width = Inches(SLAYT_G)
    sunum.slide_height = Inches(SLAYT_Y)
    slaytlari_olustur(sunum, degerler, etiketler)
    ust_alt_bilgi_ekle(sunum)
    dosya_ozelliklerini_temizle(sunum)
    sunum.save(SUNUM_YOLU)
    app_xml_duzelt(SUNUM_YOLU, len(sunum.slides), 2)

    sozcukler, dakika = notlarin_suresi(sunum)
    print(f"Sunum kaydedildi: {SUNUM_YOLU} ({len(sunum.slides)} slayt, "
          f"{os.path.getsize(SUNUM_YOLU) / 1e6:.1f} MB)")
    print(f"Konuşmacı notları: {sum(sozcukler)} sözcük, slayt başına {min(sozcukler)}-{max(sozcukler)}; "
          f"tahmini süre ≈ {dakika:.1f} dakika (dakikada {KONUSMA_HIZI} sözcük)")


if __name__ == "__main__":
    main()
