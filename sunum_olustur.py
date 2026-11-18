"""
sunum_olustur.py - Sunum taslağını (pptx) otomatik üretir
=========================================================

Amaç:
    Deney sonuçlarından rapor/sunum.pptx taslağını üretmek. Sunum 20 slayttan
    (başlık ve soru slaytı dahil) oluşur ve en az 20 dakikalık bir konuşma için tasarlanmıştır.
    Her slaytın konuşmacı notu vardır.

Elle tamamlanması gereken yerler [BURAYI KENDİ CÜMLELERİNLE YAZ] ile işaretlidir.

Önce deneyler çalıştırılmış olmalıdır:
    python deney_calistir.py
    python sunum_olustur.py
"""

import os
import sys

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

import rapor_olustur
import veri_seti_listesi

SUNUM_YOLU = os.path.join("rapor", "sunum.pptx")
GRAFIK_KLASORU = rapor_olustur.GRAFIK_KLASORU
ORNEK_KLASORU = rapor_olustur.ORNEK_KLASORU
YAZ = rapor_olustur.YAZ

# Slayt boyutu (16:9) ve renkler
SLAYT_G = 13.333
SLAYT_Y = 7.5
LACIVERT = RGBColor(0x1F, 0x3A, 0x5F)
GRI = RGBColor(0x40, 0x40, 0x40)
ACIK_MAVI = RGBColor(0xDD, 0xE8, 0xF5)


# ---------------------------------------------------------------------------
# Slayt oluşturan yardımcı fonksiyonlar
# ---------------------------------------------------------------------------

def slayt_ekle(sunum, baslik, notlar):
    """Başlığı ve konuşmacı notu olan boş bir slayt ekler."""
    slayt = sunum.slides.add_slide(sunum.slide_layouts[6])   # 6 = boş düzen

    kutu = slayt.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(SLAYT_G - 1), Inches(0.9))
    paragraf = kutu.text_frame.paragraphs[0]
    paragraf.text = baslik
    paragraf.font.size = Pt(32)
    paragraf.font.bold = True
    paragraf.font.color.rgb = LACIVERT

    # Başlığın altına ince bir çizgi
    cizgi = slayt.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(1.2),
                                   Inches(SLAYT_G - 1), Inches(0.04))
    cizgi.fill.solid()
    cizgi.fill.fore_color.rgb = LACIVERT
    cizgi.line.fill.background()

    slayt.notes_slide.notes_text_frame.text = notlar
    return slayt


def maddeler_ekle(slayt, maddeler, sol=0.6, ust=1.5, genislik=SLAYT_G - 1.2, yukseklik=5.5,
                  boyut=22):
    """Slayta madde işaretli metin ekler."""
    kutu = slayt.shapes.add_textbox(Inches(sol), Inches(ust), Inches(genislik), Inches(yukseklik))
    cerceve = kutu.text_frame
    cerceve.word_wrap = True

    for sira, madde in enumerate(maddeler):
        paragraf = cerceve.paragraphs[0] if sira == 0 else cerceve.add_paragraph()
        paragraf.text = "• " + madde
        paragraf.font.size = Pt(boyut)
        paragraf.font.color.rgb = GRI
        paragraf.space_after = Pt(10)


def resim_ekle(slayt, yol, sol, ust, en_fazla_g, en_fazla_y):
    """Resmi verilen alana oranını bozmadan sığdırarak ekler (dosya yoksa not yazar)."""
    if not os.path.exists(yol):
        maddeler_ekle(slayt, [f"(Görsel bulunamadı: {yol})"], sol, ust, en_fazla_g, 1, boyut=14)
        return

    with Image.open(yol) as resim:
        oran = resim.width / resim.height

    genislik = en_fazla_g
    yukseklik = genislik / oran
    if yukseklik > en_fazla_y:
        yukseklik = en_fazla_y
        genislik = yukseklik * oran

    # Resmi ayrılan alanın içinde yatayda ortala
    sol = sol + (en_fazla_g - genislik) / 2
    slayt.shapes.add_picture(yol, Inches(sol), Inches(ust), Inches(genislik), Inches(yukseklik))


def tablo_ekle(slayt, tablo, sol=0.5, ust=1.5, genislik=SLAYT_G - 1.0, satir_y=0.42, boyut=13):
    """pandas tablosunu slayta ekler."""
    satir_sayisi = len(tablo) + 1
    sekil = slayt.shapes.add_table(satir_sayisi, len(tablo.columns), Inches(sol), Inches(ust),
                                   Inches(genislik), Inches(satir_y * satir_sayisi))
    pptx_tablosu = sekil.table

    for sutun_no, sutun in enumerate(tablo.columns):
        hucre = pptx_tablosu.cell(0, sutun_no)
        hucre.text = str(sutun)
        hucre.text_frame.paragraphs[0].font.size = Pt(boyut)
        hucre.text_frame.paragraphs[0].font.bold = True

    for satir_no, (_, satir) in enumerate(tablo.iterrows(), start=1):
        for sutun_no, deger in enumerate(satir):
            hucre = pptx_tablosu.cell(satir_no, sutun_no)
            hucre.text = rapor_olustur.deger_metni(deger)
            hucre.text_frame.paragraphs[0].font.size = Pt(boyut)


def kutu_ciz(slayt, metin, sol, ust, genislik=2.2, yukseklik=1.0):
    """Mimari şeması için içinde yazı olan yuvarlak köşeli bir kutu çizer."""
    kutu = slayt.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(sol), Inches(ust),
                                  Inches(genislik), Inches(yukseklik))
    kutu.fill.solid()
    kutu.fill.fore_color.rgb = ACIK_MAVI
    kutu.line.color.rgb = LACIVERT
    cerceve = kutu.text_frame
    cerceve.word_wrap = True
    cerceve.paragraphs[0].text = metin
    cerceve.paragraphs[0].font.size = Pt(14)
    cerceve.paragraphs[0].font.color.rgb = LACIVERT
    return kutu


def ok_ciz(slayt, sol, ust, genislik=0.5):
    """Mimari şemasında kutular arasına sağa bakan bir ok çizer."""
    ok = slayt.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(sol), Inches(ust),
                                Inches(genislik), Inches(0.35))
    ok.fill.solid()
    ok.fill.fore_color.rgb = LACIVERT
    ok.line.fill.background()


# ---------------------------------------------------------------------------
# Slaytlar
# ---------------------------------------------------------------------------

def slayt_baslik(sunum):
    slayt = sunum.slides.add_slide(sunum.slide_layouts[6])
    kutu = slayt.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(SLAYT_G - 1.6), Inches(3.5))
    cerceve = kutu.text_frame
    cerceve.word_wrap = True
    satirlar = [
        ("Video Tabanlı Kişi/Nesne Takip Modülü", 44, True, LACIVERT),
        ("CSRT ve KCF ile takip, rota, hız ve track-loss analizi", 24, False, GRI),
        ("", 12, False, GRI),
        ("EEM474 Görüntü İşleme - Dönem Projesi (P5)", 20, False, GRI),
        ("[AD SOYAD - ÖĞRENCİ NO]   |   [TARİH]", 20, False, GRI),
    ]
    for sira, (metin, boyut, kalin, renk) in enumerate(satirlar):
        paragraf = cerceve.paragraphs[0] if sira == 0 else cerceve.add_paragraph()
        paragraf.text = metin
        paragraf.font.size = Pt(boyut)
        paragraf.font.bold = kalin
        paragraf.font.color.rgb = renk
    slayt.notes_slide.notes_text_frame.text = (
        "Süre: ~30 saniye. Kendinizi tanıtın, projenin adını söyleyin. Sunumun akışını bir "
        "cümleyle özetleyin: problem, yöntem, canlı gösterim, sonuçlar ve sınırlılıklar.")


def slayt_problem(sunum):
    slayt = slayt_ekle(sunum, "Problem Tanımı ve Hedefler", (
        "Süre: ~1,5 dakika. Nesne takibinin ne olduğunu günlük bir örnekle açıklayın (güvenlik "
        "kamerası, spor yayını). Girdi ve çıktıyı net söyleyin. Hızın neden piksel/saniye "
        f"olduğunu burada bir cümleyle belirtin; ayrıntısı sonra gelecek. {YAZ}"))
    maddeler_ekle(slayt, [
        "Nesne takibi: ilk karede seçilen hedefin sonraki karelerdeki konumunu bulmak",
        "Girdi: video + ilk karede fareyle seçilen hedef kutusu (ROI)",
        "Çıktı: her kare için kutu, merkez, hız (piksel/saniye) ve durum (OK / LOST)",
        "Hedef 1: CSRT ve KCF izleyicilerini aynı arayüzde kullanmak ve karşılaştırmak",
        "Hedef 2: takibin kaybedildiği anları tespit edip dürüstçe raporlamak",
        "Hedef 3: beş zorluk senaryosunda ground-truth ile nicel doğrulama",
    ])


def slayt_mimari(sunum):
    slayt = slayt_ekle(sunum, "Sistem Mimarisi", (
        "Süre: ~1,5 dakika. Soldan sağa veri akışını anlatın: video okunur, ROI seçilir, her "
        "karede tracker güncellenir, analiz modülü kayıt satırını üretir, rapor modülü çizer ve "
        "kaydeder. Her kutunun ayrı bir Python dosyası olduğunu ve arayüz, komut satırı ve "
        "deney betiğinin aynı takip oturumunu kullandığını vurgulayın."))
    kutular = ["Video girişi\nvideo_giris.py", "ROI seçimi\ngui.py", "Tracker\ntracker.py\n(CSRT / KCF)",
               "Analiz\nanaliz.py", "Rapor\nrapor.py"]
    sol = 0.5
    for sira, metin in enumerate(kutular):
        kutu_ciz(slayt, metin, sol, 1.8, yukseklik=1.2)
        if sira < len(kutular) - 1:
            ok_ciz(slayt, sol + 2.25, 2.2, 0.35)
        sol += 2.6

    kutu_ciz(slayt, "Kalman + yeniden tespit\nkalman_tahmin.py (isteğe bağlı)", 5.2, 3.5, 2.9, 0.9)
    kutu_ciz(slayt, "Doğrulama\ndogrulama.py + deney_calistir.py", 9.0, 3.5, 3.6, 0.9)
    maddeler_ekle(slayt, [
        "takip_oturumu.py: arayüz, komut satırı ve deneyler aynı takip kodunu kullanır",
        "Çıktılar: takip CSV'si, olay CSV'si, rota ve hız grafikleri, işlenmiş video",
    ], ust=4.9, yukseklik=2, boyut=20)


def slayt_kcf(sunum):
    slayt = slayt_ekle(sunum, "Yöntem: KCF (Kernelized Correlation Filters)", (
        "Süre: ~1,5 dakika. Korelasyon filtresi fikrini sade anlatın: hedefin görünümünü bir "
        "filtre olarak öğreniyoruz, yeni karede filtrenin en yüksek yanıt verdiği yer hedefin "
        "yeni konumu. Döngüsel öteleme ve Fourier dönüşümü sayesinde çok hızlı olduğunu "
        "söyleyin. Zayıf yanı: kutu boyutu sabit, hızlı harekette arama bölgesinden çıkabilir. "
        "Kaynak: Henriques ve ark., TPAMI 2015."))
    maddeler_ekle(slayt, [
        "Hedefin görünümünü bir korelasyon filtresi olarak öğrenir",
        "Eğitim örnekleri: hedef parçasının tüm döngüsel ötelemeleri",
        "Dolaşımlı (circulant) yapı sayesinde hesap Fourier uzayında yapılır → çok hızlı",
        "Yeni karede: filtre yanıtının en yüksek olduğu nokta = yeni konum",
        "Yanıt eşiğin altına düşerse izleyici \"kayıp\" bildirir",
        "Zayıf yanı: kutu boyutu sabittir (ölçek değişimini izlemez)",
    ])


def slayt_csrt(sunum):
    slayt = slayt_ekle(sunum, "Yöntem: CSRT (CSR-DCF)", (
        "Süre: ~1,5 dakika. CSRT'nin de korelasyon filtresi olduğunu, ama iki ek fikir "
        "kullandığını anlatın. Uzamsal güvenilirlik: kutunun içindeki her piksel hedefe ait "
        "değildir, filtre yalnızca hedef piksellerinden öğrenir. Kanal güvenilirliği: hangi "
        "öznitelik kanalı daha ayırt ediciyse ona daha çok güvenilir. Sonuç: daha doğru ama "
        "daha yavaş. Kaynak: Lukežič ve ark., CVPR 2017."))
    maddeler_ekle(slayt, [
        "KCF gibi korelasyon filtresi tabanlıdır; iki ek fikir kullanır",
        "Uzamsal güvenilirlik haritası: filtre yalnızca hedefe ait piksellerden öğrenir",
        "Kanal güvenilirliği: öznitelik kanalları (HOG, renk) ağırlıklandırılır",
        "Hedefin ölçeğini de kestirir (kutu boyutu değişebilir)",
        "KCF'ye göre daha doğru, fakat belirgin biçimde daha yavaş",
        "Yöntemler arasındaki doğruluk-hız ödünleşimi deneylerde ölçülmüştür",
    ])


def slayt_hesaplar(sunum):
    slayt = slayt_ekle(sunum, "Merkez, Rota, Hız ve Track-Loss", (
        "Süre: ~2 dakika. Formülleri tek tek okuyun. Hızın neden yalnızca ardışık iki OK "
        "karede hesaplandığını örnekle açıklayın: hedef 1 saniye kayıp kalıp 300 piksel ötede "
        "bulunursa, bu farkı tek kareye yazmak 9000 px/s gibi anlamsız bir hız verirdi. "
        "Kalibrasyon notunu burada vurgulayın: aynı yürüme hızı, kameraya yakınken daha büyük "
        "piksel hızı verir. Köşeye sıçrama denetimini de anlatın."))
    maddeler_ekle(slayt, [
        "Merkez:  cx = x + w/2 ,  cy = y + h/2",
        "Zaman:  t = kare_no / fps",
        "Hız = ardışık iki OK karedeki merkez mesafesi / geçen süre  [piksel/saniye]",
        "İlk karede ve kayıptan sonraki ilk OK karede hız boş bırakılır",
        "LOST: izleyici başarısız, kutu geçersiz / kadraj dışında veya kayıp sonrası uzağa sıçramış",
        "Olaylar: OK→LOST = kayıp,  LOST→OK = yeniden görünme (kare ve zamanla kaydedilir)",
        "Kamera kalibre edilmediği için hız fiziksel birim (m/s) değil, piksel/saniyedir",
    ], boyut=20)


def slayt_kalman(sunum):
    slayt = slayt_ekle(sunum, "Kalman Tahmini ve Yeniden Tespit (isteğe bağlı)", (
        "Süre: ~2 dakika. Bu özelliğin varsayılan olarak kapalı olduğunu söyleyin. Kalman "
        "filtresinin sabit hız modeliyle hedefin nereye gideceğini tahmin ettiğini, kayıp "
        "anında bu tahminin sarı işaretle gösterildiğini anlatın. Şablon eşleştirme: ilk "
        "karedeki hedef görüntüsünü tahminin çevresinde arıyoruz. En önemli nokta: tahmin "
        "edilen kareler CSV'de yine LOST yazılır, çünkü tahmin ölçüm değildir. Kaynak: Kalman 1960."))
    maddeler_ekle(slayt, [
        "Kalman filtresi: durum [cx, cy, vx, vy], sabit hız modeli",
        "Takip başarılıyken filtre, izleyicinin verdiği merkezle düzeltilir",
        "Kayıp anında tahmin edilen konum 30 kare boyunca sarı işaretle gösterilir",
        "İlk karedeki hedef şablonu, tahminin çevresinde cv2.matchTemplate ile aranır",
        "Skor eşiği (0,65) aşarsa izleyici bulunan konumda yeniden başlatılır",
        "Dürüst ölçüm: tahmin edilen kareler CSV'de yine LOST; yeniden tespit ayrı olay olarak kaydedilir",
    ], boyut=20)


def slayt_gui(sunum):
    slayt = slayt_ekle(sunum, "Grafik Arayüz", (
        "Süre: ~1 dakika. Ekran görüntüsü üzerinden pencereyi tanıtın: solda video ve "
        "butonlar, sağda Takip Bilgileri paneli, altta durum çubuğu. ROI'nin doğrudan bu "
        "pencerede fareyle seçildiğini ve takip sırasında arayüzün donmadığını (after "
        "döngüsü) söyleyin. Ayrıntıyı canlı gösterimde göstereceksiniz."))
    resim_ekle(slayt, rapor_olustur.GUI_EKRAN_GORUNTUSU, 0.5, 1.45, SLAYT_G - 1.0, 5.8)


def slayt_demo(sunum):
    slayt = slayt_ekle(sunum, "Canlı Gösterim", (
        "Süre: ~4 dakika. Adımlar rapor/DEMO_PLANI.md dosyasında. Sırayla: (1) S1 videosunda "
        "CSRT ile sorunsuz takip, (2) S3 veya S4 videosunda KCF ile kayıp, (3) aynı videoda "
        "Kalman seçeneği açıkken yeniden tespit, (4) CSV ve grafiklerin gösterilmesi. Bir "
        "sorun çıkarsa önceden kaydedilmiş işlenmiş videoyu oynatın."))
    maddeler_ekle(slayt, [
        "1. Normal hareket videosu: ROI seç → CSRT ile takip → rota ve hız bilgisi",
        "2. Kapanma / kadrajdan çıkma videosu: KCF ile takip kaybı (kırmızı uyarı)",
        "3. Aynı video, Kalman açık: tahmin işareti ve yeniden tespit",
        "4. Çıktılar: takip CSV'si, olay listesi, rota ve hız grafikleri",
        "Yedek plan: önceden kaydedilmiş işlenmiş videolar",
    ])


def slayt_veri_seti(sunum, liste):
    slayt = slayt_ekle(sunum, "Veri Seti ve Senaryolar", (
        "Süre: ~1,5 dakika. Beş senaryoyu sayın. Üç kaynak türünü açıklayın: sentetik "
        "videolarda ground-truth kesin bilinir; OTB akademik bir kıyaslama veri setidir ve "
        "diziler nitelik etiketlerine göre seçildi; kendi çekimlerinizi elle etiketlediniz. "
        f"{YAZ} (kendi videolarınızı nerede, nasıl çektiğinizi anlatın)"))
    liste = liste.copy()
    liste["tur"] = liste["kaynak"].apply(rapor_olustur.kaynak_turu)
    dagilim = liste.groupby(["senaryo", "tur"]).size().unstack(fill_value=0)
    dagilim["Toplam"] = dagilim.sum(axis=1)
    dagilim = dagilim.reset_index().rename(columns={"senaryo": "Senaryo"})
    tablo_ekle(slayt, dagilim, ust=1.5, boyut=16, satir_y=0.5)
    maddeler_ekle(slayt, [
        f"Toplam {len(liste)} video; ground-truth biçimi: frame,x,y,w,h",
        "Başlangıç kutusu ground-truth'taki ilk dolu kareden alınır (tekrarlanabilirlik)",
    ], ust=5.0, yukseklik=2, boyut=20)


def slayt_metrikler(sunum):
    slayt = slayt_ekle(sunum, "Değerlendirme Metrikleri", (
        "Süre: ~1,5 dakika. IoU'yu iki dikdörtgen çizerek anlatın (kesişim bölü birleşim). "
        "Dört durumu açıklayın; özellikle GT boşken takibin sürmesinin 'yanlış takip' "
        "sayıldığını ve GT varken LOST karenin IoU = 0 alındığını vurgulayın. Bu kurallar "
        "izleyicinin dürüstçe 'kaybettim' demesini ödüllendirir."))
    maddeler_ekle(slayt, [
        "IoU = kesişim alanı / birleşim alanı   (0 ile 1 arası)",
        "Merkez hatası = iki kutunun merkezleri arasındaki uzaklık (piksel)",
        "Başarı oranı = IoU ≥ 0,5 olan karelerin oranı",
        "Hassasiyet = merkez hatası ≤ 20 px olan karelerin oranı",
        "Track-loss yüzdesi, yanlış takip kare sayısı, işlem hızı (kare/saniye)",
        "GT var + LOST → IoU = 0   |   GT boş + OK → yanlış takip   |   GT boş + LOST → doğru davranış",
    ], boyut=20)


def slayt_genel_sonuc(sunum, sonuclar):
    slayt = slayt_ekle(sunum, "Sonuçlar: Genel Karşılaştırma", (
        "Süre: ~2 dakika. Tabloyu satır satır okumayın; iki ana mesajı verin: doğrulukta "
        "hangi yöntem önde, hızda hangisi önde. Kalman satırlarının track-loss yüzdesini "
        f"nasıl değiştirdiğine dikkat çekin. {YAZ} (tablodan çıkardığınız ana sonuç)"))
    tablo = rapor_olustur.metrik_tablosu(sonuclar, ["yontem"]).rename(columns={"yontem": "Yöntem"})
    tablo_ekle(slayt, tablo, ust=1.6, boyut=15, satir_y=0.55)
    maddeler_ekle(slayt, [
        f"{sonuclar['video'].nunique()} videonun ortalaması; her video dört yöntemle çalıştırıldı",
        f"{YAZ}",
    ], ust=4.8, yukseklik=2, boyut=20)


def slayt_senaryo_grafikleri(sunum):
    slayt = slayt_ekle(sunum, "Sonuçlar: Senaryolara Göre", (
        "Süre: ~2 dakika. Soldaki grafik ortalama IoU, sağdaki track-loss yüzdesi. Hangi "
        "senaryonun en zor olduğunu ve nedenini söyleyin. S3 ve S4'te Kalman'lı ve Kalman'sız "
        f"sütunlar arasındaki farkı gösterin. {YAZ}"))
    resim_ekle(slayt, os.path.join(GRAFIK_KLASORU, "karsilastirma_ortalama_iou.png"),
               0.3, 1.5, 6.3, 5.5)
    resim_ekle(slayt, os.path.join(GRAFIK_KLASORU, "karsilastirma_track_loss_yuzdesi.png"),
               6.7, 1.5, 6.3, 5.5)


def slayt_egriler(sunum):
    slayt = slayt_ekle(sunum, "Sonuçlar: Başarı ve Hassasiyet Eğrileri", (
        "Süre: ~1,5 dakika. Başarı eğrisi: yatay eksen IoU eşiği, dikey eksen o eşiği geçen "
        "karelerin oranı; eğri ne kadar yukarıdaysa o kadar iyi, AUC tek sayılık özet. "
        "Hassasiyet eğrisi: merkez hatası eşiğine göre aynı fikir; 20 piksel standart "
        "eşiktir. Bu iki eğri OTB kıyaslamasının (Wu ve ark.) önerdiği gösterimdir."))
    resim_ekle(slayt, os.path.join(GRAFIK_KLASORU, "basari_egrisi.png"), 0.3, 1.5, 6.3, 5.5)
    resim_ekle(slayt, os.path.join(GRAFIK_KLASORU, "hassasiyet_egrisi.png"), 6.7, 1.5, 6.3, 5.5)


def slayt_kcf_esigi(sunum):
    slayt = slayt_ekle(sunum, "Ek Deney: KCF Neden Bu Kadar Sık Kaybediyor?", (
        "Süre: ~2 dakika. Önce gözlemi anlatın: KCF kolay videolarda bile çok kayıp bildirdi. "
        "Sonra veri hazırlamanın suçlu olmadığını nasıl doğruladığınızı söyleyin: özgün OTB "
        "JPEG'lerinde de aynı karede kaybediyor. Neden: varsayılan detect_thresh = 0,5. "
        "Grafik ödünleşimi gösteriyor: eşik düştükçe IoU artıyor, track-loss azalıyor, ama "
        "eşik 0'da hedef yokken de takip sürüyor (yanlış takip). Ana deneyde tarafsızlık için "
        f"varsayılan değer kullanıldı. {YAZ}"))
    resim_ekle(slayt, os.path.join(GRAFIK_KLASORU, "kcf_esik_deneyi.png"), 0.4, 1.5,
               SLAYT_G - 0.8, 4.2)
    maddeler_ekle(slayt, [
        "Özgün OTB JPEG'lerinde de aynı davranış: sorun veri hazırlamada değil",
        "Eşik, \"kaybettim\" demek ile \"yanlış yeri takip etmek\" arasındaki ödünleşimi belirler",
    ], ust=5.8, yukseklik=1.5, boyut=18)


def slayt_kalman_etkisi(sunum, sonuclar):
    slayt = slayt_ekle(sunum, "Kalman ve Yeniden Tespitin Etkisi", (
        "Süre: ~1,5 dakika. Tablo yalnızca kapanma (S3) ve kadrajdan çıkma (S4) senaryolarını "
        "gösterir; yeniden tespitin işe yaraması beklenen senaryolar bunlardır. Track-loss "
        "yüzdesinin ve yeniden tespit sayısının nasıl değiştiğini söyleyin. Yeniden tespitin "
        f"yanlış yere kilitlenme riskini de belirtin. {YAZ}"))
    secim = sonuclar[sonuclar["video"].str.startswith(("S3", "S4"))]
    tablo = secim.groupby(["senaryo", "yontem"], sort=False)[
        ["ortalama_iou", "track_loss_yuzdesi", "yanlis_takip_sayisi", "yeniden_tespit_sayisi"]
    ].mean().round(3).reset_index()
    tablo.columns = ["Senaryo", "Yöntem", "Ort. IoU", "Track-loss (%)", "Yanlış takip (kare)",
                     "Yeniden tespit (adet)"]
    tablo_ekle(slayt, tablo, ust=1.6, boyut=14, satir_y=0.5)


def slayt_hata_ornekleri(sunum, kodlar, baslik, notlar):
    """Verilen senaryoların başarılı / başarısız örnek karelerini yan yana gösterir."""
    slayt = slayt_ekle(sunum, baslik, notlar)
    alan_g = (SLAYT_G - 0.8) / (2 * len(kodlar))
    sol = 0.4
    for kod in kodlar:
        for tur in ("basarili", "basarisiz"):
            resim_ekle(slayt, os.path.join(ORNEK_KLASORU, f"{kod}_{tur}.png"),
                       sol, 1.6, alan_g - 0.1, 4.6)
            sol += alan_g
    maddeler_ekle(slayt, ["Yeşil: ground-truth   Kırmızı: izleyicinin kutusu   "
                          "(her senaryo için solda başarılı, sağda başarısız örnek)"],
                  ust=6.4, yukseklik=0.8, boyut=16)


def slayt_sinirliliklar(sunum):
    slayt = slayt_ekle(sunum, "Sınırlılıklar", (
        "Süre: ~1,5 dakika. Sınırlılıkları saklamadan anlatın; bu, çalışmanın güvenilirliğini "
        "artırır. En önemlileri: hız piksel cinsinden, tek hedef, ilk kare elle seçiliyor, "
        "yeniden tespit sabit şablona dayanıyor. CSRT'nin kayıptan sonra kendi başına "
        "neredeyse hiç toparlanamadığını (175 Kalman'sız koşudan yalnızca birinde toparlandı; "
        "OpenCV davranışı) ve bunu nasıl ele aldığınızı da söyleyin."))
    maddeler_ekle(slayt, [
        "Hız piksel/saniyedir; kalibrasyon olmadan gerçek hıza çevrilemez",
        "Tek hedef takip edilir; hedef ilk karede elle seçilir",
        "Kamera hareket ederse ölçülen hız, hedefin görüntüdeki hareketinin hızıdır",
        "İzleyiciler hedefi yalnızca son konumun yakınında arar",
        "Yeniden tespit sabit şablona dayanır: dönme ve ölçek değişimine dayanıksız",
        "Kalman sabit hız varsayar; ani yön değişiminde tahmin hatalı olur",
        "OTB videolarında fps bilinmediği için 30 fps kabul edildi",
    ], boyut=20)


def slayt_sonuc(sunum):
    slayt = slayt_ekle(sunum, "Sonuç ve Gelecek Çalışmalar", (
        "Süre: ~1,5 dakika. Üç cümleyle özetleyin: ne yaptınız, ne buldunuz, ne öğrendiniz. "
        f"{YAZ} (hangi izleyiciyi hangi durumda önerirsiniz?) Gelecek çalışma olarak "
        "kalibrasyon, otomatik tespit ve çoklu hedefi sayın."))
    maddeler_ekle(slayt, [
        "CSRT ve KCF ile çalışan, arayüzlü bir takip modülü geliştirildi",
        "Rota, piksel hızı ve track-loss olayları CSV olarak kaydediliyor",
        "Beş senaryoda ground-truth ile nicel doğrulama yapıldı",
        f"Ana bulgu: {YAZ}",
        "Gelecek: kalibrasyonla gerçek hız, derin öğrenme ile otomatik tespit, çoklu hedef",
    ])


def slayt_sorular(sunum):
    slayt = slayt_ekle(sunum, "Teşekkürler - Sorular", (
        "Olası sorulara hazırlık: (1) Neden derin öğrenme tabanlı bir izleyici kullanmadınız? "
        "(2) IoU eşiği neden 0,5? (3) Hız neden m/s değil? (4) Kalman kareleri neden LOST "
        "yazılıyor? (5) CSRT kayıptan sonra neden toparlanamıyor? Kaynakça slayt altında."))
    maddeler_ekle(slayt, [
        "Kaynaklar:",
        "Henriques ve ark., High-Speed Tracking with Kernelized Correlation Filters, TPAMI 2015",
        "Lukežič ve ark., Discriminative Correlation Filter with Channel and Spatial Reliability, CVPR 2017",
        "Wu, Lim, Yang, Online Object Tracking: A Benchmark, CVPR 2013; Object Tracking Benchmark, TPAMI 2015",
        "Kalman, A New Approach to Linear Filtering and Prediction Problems, 1960",
        "Kod: github.com/Erdemuzal/P5_takip",
    ], boyut=16)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    sonuclar, liste = rapor_olustur.sonuclari_oku()

    sunum = Presentation()
    sunum.slide_width = Inches(SLAYT_G)
    sunum.slide_height = Inches(SLAYT_Y)

    slayt_baslik(sunum)
    slayt_problem(sunum)
    slayt_mimari(sunum)
    slayt_kcf(sunum)
    slayt_csrt(sunum)
    slayt_hesaplar(sunum)
    slayt_kalman(sunum)
    slayt_gui(sunum)
    slayt_demo(sunum)
    slayt_veri_seti(sunum, liste)
    slayt_metrikler(sunum)
    slayt_genel_sonuc(sunum, sonuclar)
    slayt_senaryo_grafikleri(sunum)
    slayt_egriler(sunum)
    slayt_kcf_esigi(sunum)
    slayt_kalman_etkisi(sunum, sonuclar)
    slayt_hata_ornekleri(sunum, ["S3", "S4"], "Hata Örnekleri: Kapanma ve Kadrajdan Çıkma", (
        "Süre: ~2 dakika. Her senaryo için soldaki kare başarılı, sağdaki başarısız örnek. "
        "Kapanmada hedefin engelin arkasında kaldığını, kadrajdan çıkmada izleyicinin doğru "
        "biçimde LOST bildirdiğini ama hedef geri döndüğünde her zaman toparlanamadığını "
        f"anlatın. Diğer senaryoların örnekleri raporda. {YAZ}"))
    slayt_sinirliliklar(sunum)
    slayt_sonuc(sunum)
    slayt_sorular(sunum)

    os.makedirs(os.path.dirname(SUNUM_YOLU), exist_ok=True)
    sunum.save(SUNUM_YOLU)
    print(f"Sunum taslağı yazıldı: {SUNUM_YOLU} ({len(sunum.slides)} slayt)")


if __name__ == "__main__":
    main()
