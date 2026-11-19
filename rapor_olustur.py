"""
rapor_olustur.py - Teknik rapor taslağını (docx) otomatik üretir
================================================================

Amaç:
    Deney sonuçlarından (ciktilar/ klasörü) rapor/teknik_rapor.docx
    taslağını üretmek. Tablolar ve grafikler otomatik eklenir.

Taslakta elle tamamlanması gereken yerler kırmızı renkle işaretlidir:
    [BURAYI KENDİ CÜMLELERİNLE YAZ]  -> yorum / değerlendirme gereken yerler
    [DOĞRULA]                        -> ayrıntısı kontrol edilmesi gereken kaynaklar

Önce deneyler çalıştırılmış olmalıdır:
    python deney_calistir.py
    python rapor_olustur.py
"""

import os
import sys

import cv2
import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

import rapor
import veri_seti_listesi

CIKTI_KLASORU = "ciktilar"
GRAFIK_KLASORU = os.path.join(CIKTI_KLASORU, "grafikler")
ORNEK_KLASORU = os.path.join(CIKTI_KLASORU, "ornek_kareler")
DENEY_KLASORU = os.path.join(CIKTI_KLASORU, "deney")
RAPOR_KLASORU = "rapor"
RAPOR_YOLU = os.path.join(RAPOR_KLASORU, "teknik_rapor.docx")
GUI_EKRAN_GORUNTUSU = os.path.join(RAPOR_KLASORU, "gorseller", "gui_ekran.png")

YAZ = "[BURAYI KENDİ CÜMLELERİNLE YAZ]"
DOGRULA = "[DOĞRULA]"

# Rapor tablolarında kullanılan sütunlar: (CSV sütunu, tablo başlığı)
METRIK_SUTUNLARI = [
    ("ortalama_iou", "Ort. IoU"),
    ("ortalama_merkez_hatasi", "Ort. merkez hatası (px)"),
    ("basari_orani", "Başarı oranı"),
    ("hassasiyet", "Hassasiyet"),
    ("track_loss_yuzdesi", "Track-loss (%)"),
    ("yanlis_takip_sayisi", "Yanlış takip (kare)"),
    ("fps_islem", "Hız (kare/s)"),
]


# ---------------------------------------------------------------------------
# Belgeye içerik ekleyen yardımcı fonksiyonlar
# ---------------------------------------------------------------------------

def paragraf(belge, metin, kalin=False, italik=False):
    """Belgeye bir paragraf ekler. YAZ / DOGRULA işaretleri kırmızı yazılır."""
    p = belge.add_paragraph()
    p.paragraph_format.space_after = Pt(6)

    # Metni işaretlere göre böl; işaretleri kırmızı ve kalın yaz
    kalan = metin
    while kalan:
        konumlar = [(kalan.find(isaret), isaret) for isaret in (YAZ, DOGRULA) if isaret in kalan]
        if not konumlar:
            parca = p.add_run(kalan)
            parca.bold, parca.italic = kalin, italik
            break
        konum, isaret = min(konumlar)
        if konum > 0:
            parca = p.add_run(kalan[:konum])
            parca.bold, parca.italic = kalin, italik
        vurgu = p.add_run(isaret)
        vurgu.bold = True
        vurgu.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
        kalan = kalan[konum + len(isaret):]
    return p


def madde(belge, metin):
    """Belgeye madde işaretli bir satır ekler."""
    belge.add_paragraph(metin, style="List Bullet")


def formul(belge, metin):
    """Formülü ortalanmış ve italik olarak ekler."""
    p = belge.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    parca = p.add_run(metin)
    parca.italic = True
    parca.font.size = Pt(11)


def tablo_ekle(belge, tablo, baslik):
    """pandas tablosunu (DataFrame) başlığıyla birlikte belgeye ekler."""
    aciklama = belge.add_paragraph()
    parca = aciklama.add_run(baslik)
    parca.bold = True
    parca.font.size = Pt(9)

    docx_tablosu = belge.add_table(rows=1, cols=len(tablo.columns))
    docx_tablosu.style = "Light Grid Accent 1"

    for sira, sutun in enumerate(tablo.columns):
        hucre = docx_tablosu.rows[0].cells[sira]
        hucre.text = str(sutun)
        hucre.paragraphs[0].runs[0].font.size = Pt(8)
        hucre.paragraphs[0].runs[0].bold = True

    for _, satir in tablo.iterrows():
        hucreler = docx_tablosu.add_row().cells
        for sira, deger in enumerate(satir):
            hucreler[sira].text = deger_metni(deger)
            hucreler[sira].paragraphs[0].runs[0].font.size = Pt(8)

    belge.add_paragraph()


def deger_metni(deger):
    """Tablo hücresine yazılacak metni üretir (ondalıklı sayıları kısaltır)."""
    if isinstance(deger, float):
        if pd.isna(deger):
            return "-"
        return f"{deger:.3f}".rstrip("0").rstrip(".")
    return str(deger)


def resim_ekle(belge, yol, genislik_cm, alt_yazi):
    """Resmi alt yazısıyla ekler; dosya yoksa bunu belirten bir not yazar."""
    if not os.path.exists(yol):
        paragraf(belge, f"(Görsel bulunamadı: {yol})", italik=True)
        return
    belge.add_picture(yol, width=Cm(genislik_cm))
    belge.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = belge.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    parca = p.add_run(alt_yazi)
    parca.italic = True
    parca.font.size = Pt(9)


# ---------------------------------------------------------------------------
# Sonuç tablolarının hazırlanması
# ---------------------------------------------------------------------------

def metrik_tablosu(sonuclar, grup_sutunlari):
    """Sonuçları verilen sütunlara göre gruplayıp metriklerin ortalamasını alır."""
    sutunlar = [ad for ad, _ in METRIK_SUTUNLARI]
    tablo = sonuclar.groupby(grup_sutunlari, sort=False)[sutunlar].mean().reset_index()
    tablo = tablo.rename(columns=dict(METRIK_SUTUNLARI))
    return tablo.round(3)


def kaynak_turu(kaynak):
    """Kaynak metnini kısa türe çevirir: sentetik / OTB / kendi çekimim."""
    if kaynak.startswith("OTB"):
        return "OTB"
    return kaynak


def ornek_grafikleri_uret(sonuclar):
    """Rapor için örnek bir rota ve hız grafiği üretir.

    Kayıp olayı içeren bir deney seçilir (hız grafiğinde LOST aralığı görünsün).
    Çıktı: (rota_yolu, hiz_yolu, aciklama) veya uygun deney yoksa None.
    """
    adaylar = sonuclar[(sonuclar["yontem"] == "KCF+Kalman") & (sonuclar["kayip_olay_sayisi"] > 0)]
    if len(adaylar) == 0:
        adaylar = sonuclar
    if len(adaylar) == 0:
        return None
    secilen = adaylar.sort_values("ortalama_iou", ascending=False).iloc[0]

    tablo = pd.read_csv(secilen["takip_csv"])
    cap = cv2.VideoCapture(os.path.join(veri_seti_listesi.VIDEO_KLASORU, secilen["video"]))
    okundu, ilk_kare = cap.read()
    cap.release()

    rota_yolu = os.path.join(GRAFIK_KLASORU, "ornek_rota.png")
    hiz_yolu = os.path.join(GRAFIK_KLASORU, "ornek_hiz.png")
    rapor.rota_grafigi(tablo, rota_yolu, ilk_kare if okundu else None)
    rapor.hiz_grafigi(tablo, hiz_yolu)
    return rota_yolu, hiz_yolu, f"{secilen['video']}, {secilen['yontem']}"


# ---------------------------------------------------------------------------
# Rapor bölümleri
# ---------------------------------------------------------------------------

def kapak(belge):
    belge.add_heading("Video Tabanlı Kişi/Nesne Takip Modülü", level=0)
    paragraf(belge, "EEM474 Görüntü İşleme - Dönem Projesi (P5) Teknik Raporu", kalin=True)
    paragraf(belge, "Hazırlayan: [AD SOYAD - ÖĞRENCİ NO]   |   Tarih: [TARİH]")
    paragraf(belge, "Bu belge deney sonuçlarından otomatik üretilmiş bir TASLAKTIR. Kırmızı "
                    f"işaretli {YAZ} ve {DOGRULA} yerleri teslimden önce tamamlanmalıdır.",
             italik=True)


def bolum_ozet(belge, sonuclar):
    belge.add_heading("Özet", level=1)
    genel = sonuclar.groupby("yontem", sort=False)[["ortalama_iou", "basari_orani",
                                                    "fps_islem"]].mean()
    paragraf(belge,
             "Bu projede, bir videoda kullanıcının seçtiği tek bir hedefi (kişi veya nesne) "
             "OpenCV'nin CSRT ve KCF izleyicileriyle (tracker) kare kare takip eden, hedefin "
             "rotasını, piksel tabanlı hızını ve takibin kaybedildiği anları kaydeden bir "
             "yazılım modülü geliştirilmiştir. Modül, Tkinter tabanlı bir grafik arayüz ve bir "
             "komut satırı aracı içerir. İsteğe bağlı olarak Kalman filtresiyle konum tahmini "
             "ve şablon eşleştirmeyle yeniden tespit yapılabilir.")
    paragraf(belge,
             f"Sistem {sonuclar['video'].nunique()} videoluk bir veri seti üzerinde, beş "
             "senaryoda (normal hareket, hızlı hareket, kısa süreli kapanma, kadrajdan çıkma, "
             "kamera hareketi / düşük ışık) ground-truth ile doğrulanmıştır. Tüm videoların "
             f"ortalamasında CSRT {genel.loc['CSRT', 'ortalama_iou']:.3f}, KCF "
             f"{genel.loc['KCF', 'ortalama_iou']:.3f} ortalama IoU değerine ulaşmış; işlem hızı "
             f"CSRT için ortalama {genel.loc['CSRT', 'fps_islem']:.0f}, KCF için "
             f"{genel.loc['KCF', 'fps_islem']:.0f} kare/saniye olarak ölçülmüştür.")
    paragraf(belge, f"{YAZ} (Özetin son cümlesi: en önemli bulgu ve çıkarımınız.)")


def bolum_giris(belge):
    belge.add_heading("1. Giriş ve Problem Tanımı", level=1)
    paragraf(belge,
             "Nesne takibi (object tracking), bir videonun ilk karesinde konumu verilen bir "
             "hedefin sonraki karelerdeki konumunun otomatik olarak bulunması problemidir. "
             "Güvenlik kameraları, spor analizi, insan-bilgisayar etkileşimi ve otonom "
             "araçlar gibi birçok alanda temel bir yapı taşıdır.")
    paragraf(belge, "Bu projenin problem tanımı şöyledir:")
    madde(belge, "Girdi: bir video dosyası ve ilk karede kullanıcının fareyle seçtiği hedef kutusu (ROI).")
    madde(belge, "Çıktı: her kare için hedefin sınırlayıcı kutusu, merkezi, piksel/saniye "
                 "cinsinden hızı ve takip durumu (OK / LOST).")
    madde(belge, "Ek çıktılar: rota ve hız grafikleri, track-loss olay listesi, üzerine çizim "
                 "yapılmış video.")
    paragraf(belge, "Projenin hedefleri:")
    madde(belge, "CSRT ve KCF izleyicilerini aynı arayüz altında kullanmak ve karşılaştırmak.")
    madde(belge, "Hedefin kaybedildiği durumları tespit edip dürüstçe raporlamak.")
    madde(belge, "Beş zorluk senaryosunda ground-truth ile nicel doğrulama yapmak.")
    paragraf(belge,
             "Kamera kalibre edilmediği için hız fiziksel birimde (m/s) değil, piksel/saniye "
             "cinsinden verilir. Aynı gerçek hız, hedef kameraya yakınken daha büyük, uzakken "
             "daha küçük bir piksel hızı olarak ölçülür.")
    paragraf(belge, f"{YAZ} (Bu projeyi neden seçtiğiniz ve kişisel motivasyonunuz.)")


def bolum_literatur(belge):
    belge.add_heading("2. Literatür Taraması", level=1)
    paragraf(belge,
             "Korelasyon filtresi tabanlı izleyiciler, hedefin görünümünü bir filtre olarak "
             "öğrenir ve yeni karede bu filtreyle en yüksek yanıtı veren konumu arar. "
             "Hesaplamaların Fourier uzayında yapılabilmesi bu yöntemleri çok hızlı kılar. "
             "Bolme ve arkadaşlarının MOSSE izleyicisi [6] bu yaklaşımın öncülerindendir.")
    paragraf(belge,
             "Henriques ve arkadaşları [1], hedef çevresindeki bir örneğin tüm döngüsel "
             "ötelemelerinin oluşturduğu veri matrisinin dolaşımlı (circulant) yapısından "
             "yararlanarak çekirdek (kernel) tabanlı bir korelasyon filtresinin Fourier "
             "uzayında çok verimli biçimde eğitilebileceğini göstermiştir. KCF (Kernelized "
             "Correlation Filters) adı verilen bu yöntem HOG gibi çok kanallı öznitelikleri "
             "destekler.")
    paragraf(belge,
             "Lukežič ve arkadaşları [2], CSR-DCF (Discriminative Correlation Filter with "
             "Channel and Spatial Reliability) yöntemini önermiştir. Yöntem, filtrenin "
             "yalnızca hedefe ait piksellerden öğrenmesini sağlayan bir uzamsal güvenilirlik "
             "haritası ve öznitelik kanallarını ağırlıklandıran kanal güvenilirliği kavramını "
             "kullanır. OpenCV'deki CSRT izleyicisi bu yöntemin uygulamasıdır.")
    paragraf(belge,
             "Wu ve arkadaşları [3], [4], izleyicilerin ortak bir veri seti ve ortak "
             "metriklerle karşılaştırılabilmesi için OTB (Object Tracking Benchmark) veri "
             "setini ve başarı (success) / hassasiyet (precision) eğrilerine dayalı "
             "değerlendirme yöntemini önermiştir. Dizilerin her biri aydınlatma değişimi, "
             "kapanma, hızlı hareket, kadraj dışına çıkma gibi niteliklerle etiketlenmiştir. "
             "Bu projede hem OTB'nin dizileri hem de değerlendirme yaklaşımı kullanılmıştır.")
    paragraf(belge,
             "Kalman filtresi [5], gürültülü ölçümlerden doğrusal bir dinamik sistemin "
             "durumunu özyinelemeli olarak kestiren bir yöntemdir. Takip problemlerinde "
             "hedefin konum ve hızını kestirmek, ölçüm alınamayan karelerde konumu tahmin "
             "etmek için yaygın olarak kullanılır.")
    paragraf(belge, f"{YAZ} (İsterseniz okuduğunuz başka kaynakları ekleyin; yalnızca gerçekten "
                    "incelediğiniz yayınlara atıf yapın.)")


def bolum_yontem(belge, ornek_grafikler):
    belge.add_heading("3. Yöntem", level=1)

    belge.add_heading("3.1 Sistem mimarisi", level=2)
    paragraf(belge, "Yazılım, her biri tek bir işten sorumlu küçük Python modüllerinden oluşur:")
    madde(belge, "video_giris.py: video bilgilerini (fps, çözünürlük, kare sayısı, süre) okur; ROI seçtirir.")
    madde(belge, "tracker.py: CSRT / KCF izleyicisini oluşturur, başlatır, günceller; kutuyu kadraja kırpar.")
    madde(belge, "kalman_tahmin.py: Kalman filtresi ve şablon eşleştirme ile yeniden tespit (isteğe bağlı).")
    madde(belge, "takip_oturumu.py: bir videonun takibini yürütür; arayüz, komut satırı ve deneyler ortak kullanır.")
    madde(belge, "analiz.py: her kare için kayıt satırını üretir; hız, track-loss olayları ve özet istatistik.")
    madde(belge, "rapor.py: CSV, grafikler, kare üzerine çizim ve video yazma.")
    madde(belge, "gui.py / main.py: Tkinter arayüzü ve komut satırı modu.")
    madde(belge, "dogrulama.py / deney_calistir.py: ground-truth ile değerlendirme ve toplu deneyler.")

    belge.add_heading("3.2 Video okuma ve ROI seçimi", level=2)
    paragraf(belge,
             "Video cv2.VideoCapture ile açılır; fps, genişlik, yükseklik ve kare sayısı "
             "okunur. FPS bilgisi okunamazsa (0 dönerse) güvenli bir varsayılan değer (30) "
             "kullanılır ve kullanıcı uyarılır; çünkü zaman ve hız hesapları fps değerine "
             "bağlıdır. Hedef, grafik arayüzde ilk kare üzerinde fare sürüklenerek seçilir. "
             "Görüntü pencereye sığacak biçimde küçültüldüğü için seçilen kutu, ölçek ve "
             "kenar boşlukları hesaba katılarak videonun gerçek piksel koordinatlarına "
             "dönüştürülür. Komut satırı modunda cv2.selectROI kullanılır.")

    belge.add_heading("3.3 KCF izleyicisi", level=2)
    paragraf(belge,
             "KCF [1], hedefin çevresinden alınan bir görüntü parçasıyla bir korelasyon "
             "filtresi eğitir. Eğitim örnekleri olarak bu parçanın tüm döngüsel ötelemeleri "
             "kullanılır; bu örneklerin oluşturduğu matris dolaşımlı olduğu için filtre "
             "Fourier uzayında, eleman eleman işlemlerle çok hızlı hesaplanır. Yeni karede "
             "filtre, önceki konumun çevresindeki bölgeye uygulanır ve yanıtın en yüksek "
             "olduğu nokta hedefin yeni konumu kabul edilir. OpenCV uygulamasında kutu "
             "boyutu sabittir (ölçek değişimi izlenmez) ve en yüksek yanıt bir eşiğin altına "
             "düşerse izleyici başarısız sonucunu döndürür.")

    belge.add_heading("3.4 CSRT izleyicisi", level=2)
    paragraf(belge,
             "CSRT, CSR-DCF yönteminin [2] OpenCV uygulamasıdır. KCF gibi korelasyon filtresi "
             "tabanlıdır, ancak iki ek fikir kullanır: (1) uzamsal güvenilirlik haritası, "
             "filtrenin dikdörtgen kutunun tamamından değil, hedefe ait olduğu tahmin edilen "
             "piksellerden öğrenmesini sağlar; böylece arka plan filtreye daha az karışır ve "
             "arama bölgesi büyütülebilir. (2) kanal güvenilirliği, her öznitelik kanalının "
             "(HOG, renk adları vb.) yanıtına ne kadar güvenileceğini ağırlıklandırır. CSRT "
             "ayrıca hedefin ölçeğini de kestirir. Bu ek işlemler CSRT'yi KCF'den daha doğru "
             "ama belirgin biçimde daha yavaş yapar.")

    belge.add_heading("3.5 Merkez, rota ve hız hesabı", level=2)
    paragraf(belge, "İzleyicinin döndürdüğü kutu (x, y, w, h) için merkez şöyle hesaplanır:")
    formul(belge, "cx = x + w / 2 ,   cy = y + h / 2")
    paragraf(belge, "Rota, ardışık karelerdeki merkez noktalarının birleştirilmesiyle elde edilir. "
                    "Zaman ve hız:")
    formul(belge, "t = kare_no / fps")
    formul(belge, "hız = √((cxₙ − cxₙ₋₁)² + (cyₙ − cyₙ₋₁)²) / (tₙ − tₙ₋₁)     [piksel/saniye]")
    paragraf(belge,
             "Hız yalnızca ardışık iki kare de başarılı (OK) ise hesaplanır. İlk karede ve bir "
             "kayıptan sonraki ilk başarılı karede hız boş bırakılır; aksi halde kayıp süresi "
             "boyunca oluşan konum farkı tek bir kareye yazılıp gerçek dışı bir hız üretirdi.")
    if ornek_grafikler is not None:
        rota_yolu, hiz_yolu, aciklama = ornek_grafikler
        resim_ekle(belge, rota_yolu, 15, f"Şekil: Örnek rota grafiği ({aciklama}).")
        resim_ekle(belge, hiz_yolu, 13, f"Şekil: Örnek hız grafiği; kırmızı bölgeler takip kaybını gösterir ({aciklama}).")

    belge.add_heading("3.6 Track-loss (takip kaybı) tespiti", level=2)
    paragraf(belge, "Bir kare aşağıdaki durumlardan birinde LOST (kayıp) sayılır:")
    madde(belge, "İzleyici başarısız sonucu döndürürse.")
    madde(belge, "Dönen kutu geçersizse: genişlik/yükseklik sıfır veya negatifse ya da kutu tamamen kadraj dışındaysa.")
    madde(belge, "Bir kayıptan sonra dönen kutu, hedefin son görüldüğü yerden kutu boyutunun iki "
                 "katından daha uzağa sıçramışsa (tutarlılık denetimi).")
    paragraf(belge,
             "Üçüncü denetim, deneyler sırasında gözlenen bir davranış nedeniyle eklenmiştir: "
             "kullanılan OpenCV sürümünde CSRT, hedefi bir kez kaybettikten sonraki karelerde "
             "görüntünün sol üst köşesinde sahte bir kutu döndürmektedir. Bu kutular kabul "
             "edilmez. Kutu kadrajdan kısmen taşıyorsa kadraj sınırlarına kırpılır. LOST "
             "karelerde CSV'deki sayısal sütunlar boş bırakılır; OK→LOST geçişleri \"kayıp\", "
             "LOST→OK geçişleri \"yeniden görünme\" olayı olarak kare numarası ve zamanıyla "
             "kaydedilir.")

    belge.add_heading("3.7 Kalman filtresi ve yeniden tespit (isteğe bağlı)", level=2)
    paragraf(belge,
             "Bu özellik varsayılan olarak kapalıdır. Açıldığında hedef merkezi, durumu "
             "[cx, cy, vx, vy] olan sabit hız modelli bir Kalman filtresiyle [5] izlenir:")
    formul(belge, "cxₙ = cxₙ₋₁ + vx ,   cyₙ = cyₙ₋₁ + vy ,   ölçüm = [cx, cy]")
    paragraf(belge,
             "İzleyici başarılı olduğu sürece filtre, izleyicinin verdiği merkezle düzeltilir. "
             "Hedef kaybedildiğinde filtrenin tahmin ettiği konum 30 kare boyunca ekranda sarı "
             "bir işaretle gösterilir. Aynı anda, ilk karede kesilen hedef şablonu tahmin "
             "edilen konumun çevresinde cv2.matchTemplate (normalize korelasyon katsayısı) "
             "ile aranır; arama bölgesi kayıp süresi uzadıkça büyütülür. Eşleşme skoru 0,65 "
             "eşiğini aşarsa izleyici bulunan konumda yeniden başlatılır.")
    paragraf(belge,
             "Dürüst ölçüm ilkesi gereği, Kalman ile tahmin edilen kareler CSV'ye yine LOST "
             "olarak yazılır; çünkü tahmin bir ölçüm değildir. Şablonla bulunan kareler olay "
             "listesine ayrıca \"yeniden tespit\" olarak kaydedilir.")


def bolum_deney_duzenegi(belge, liste):
    belge.add_heading("4. Deney Düzeneği ve Veri Seti", level=1)
    paragraf(belge,
             f"Veri seti toplam {len(liste)} videodan oluşur ve beş senaryoyu kapsar. Üç tür "
             "kaynak kullanılmıştır: (1) ground-truth'u kesin olarak bilinen sentetik videolar, "
             "(2) OTB-100 veri setinden [3], [4] nitelik etiketlerine göre seçilen gerçek "
             "diziler, (3) telefonla çekilip elle etiketlenen videolar.")

    liste = liste.copy()
    liste["tur"] = liste["kaynak"].apply(kaynak_turu)
    dagilim = liste.groupby(["senaryo", "tur"]).size().unstack(fill_value=0).reset_index()
    dagilim = dagilim.rename(columns={"senaryo": "Senaryo"})
    tablo_ekle(belge, dagilim, "Tablo: Senaryolara ve kaynak türüne göre video sayıları")

    gosterilecek = liste[["video", "senaryo", "kaynak", "cozunurluk", "sure_s", "kare_sayisi",
                          "gt_araligi"]]
    gosterilecek.columns = ["Video", "Senaryo", "Kaynak", "Çözünürlük", "Süre (s)", "Kare",
                            "GT aralığı"]
    tablo_ekle(belge, gosterilecek, "Tablo: Veri setindeki videolar")

    paragraf(belge,
             "Sentetik videolarda dokulu bir arka plan üzerinde dokulu bir nesne hareket "
             "eder; kapanma senaryosunda nesnenin önünden bir engel geçer, kadrajdan çıkma "
             "senaryosunda nesne görüntünün dışına çıkıp geri döner, beşinci senaryoda arka "
             "plan kayar (kamera hareketi) veya ışık azalır ve gürültü eklenir. OTB dizileri "
             "resim dizisi olarak dağıtıldığından 30 fps kabul edilerek videoya çevrilmiştir; "
             "bu videolardaki hız değerleri bu kabule bağlıdır.")
    paragraf(belge, "Deney protokolü:")
    madde(belge, "Her video dört yöntemle çalıştırılır: CSRT, CSRT+Kalman, KCF, KCF+Kalman.")
    madde(belge, "Başlangıç kutusu, tekrarlanabilirlik için ground-truth'taki ilk dolu kareden alınır.")
    madde(belge, "İzleyici video boyunca yeniden başlatılmaz (Kalman seçeneğindeki yeniden tespit dışında).")
    madde(belge, "İşlem hızı yalnızca takip adımının süresinden hesaplanır (çizim ve dosya yazma dahil değildir).")
    paragraf(belge, f"Donanım ve yazılım: {YAZ} (bilgisayarınızın işlemcisi, RAM, işletim sistemi; "
                    f"Python {sys.version_info.major}.{sys.version_info.minor}, OpenCV {cv2.__version__}).")
    paragraf(belge, f"Kendi çektiğim videolar: {YAZ} (hangi senaryolar için kaç video çektiğiniz, "
                    "nasıl etiketlediğiniz).")


def bolum_metrikler(belge):
    belge.add_heading("5. Metrikler", level=1)
    paragraf(belge, "İzleyicinin kutusu A, ground-truth kutusu B olmak üzere:")
    formul(belge, "IoU = alan(A ∩ B) / alan(A ∪ B)")
    formul(belge, "Merkez hatası = √((cx_A − cx_B)² + (cy_A − cy_B)²)     [piksel]")
    formul(belge, "Başarı oranı = (IoU ≥ 0,5 olan kare sayısı) / (GT'si olan kare sayısı)")
    formul(belge, "Hassasiyet = (merkez hatası ≤ 20 px olan kare sayısı) / (GT'si olan kare sayısı)")
    formul(belge, "Track-loss yüzdesi = 100 × (LOST kare sayısı) / (toplam kare sayısı)")
    paragraf(belge, "Ground-truth ile izleyici sonucunun dört olası birleşimi şöyle ele alınır:")
    kurallar = pd.DataFrame([
        ["var", "OK", "IoU ve merkez hatası hesaplanır"],
        ["var", "LOST", "IoU = 0 sayılır; merkez hatası ortalamaya girmez"],
        ["boş", "LOST", "Doğru davranış; IoU hesabına girmez"],
        ["boş", "OK", "\"Yanlış takip\" karesi olarak sayılır"],
    ], columns=["Ground-truth", "Takip", "Değerlendirme"])
    tablo_ekle(belge, kurallar, "Tablo: Değerlendirme kuralları")
    paragraf(belge,
             "Başarı eğrisi, IoU eşiği 0'dan 1'e değiştirilirken başarılı kare oranını "
             "gösterir; eğrinin altında kalan alan (AUC) tek sayılık bir özet verir. "
             "Hassasiyet eğrisi, merkez hatası eşiği 0'dan 50 piksele değiştirilirken başarılı "
             "kare oranını gösterir [3]. İşlem hızı, saniyede işlenen kare sayısıdır.")


def bolum_sonuclar(belge, sonuclar):
    belge.add_heading("6. Sonuçlar", level=1)

    genel = metrik_tablosu(sonuclar, ["yontem"]).rename(columns={"yontem": "Yöntem"})
    tablo_ekle(belge, genel, f"Tablo: Tüm videoların ortalaması ({sonuclar['video'].nunique()} video)")

    kaynakli = sonuclar.copy()
    kaynakli["Kaynak"] = kaynakli["kaynak"].apply(kaynak_turu)
    kaynak_tablosu = metrik_tablosu(kaynakli, ["Kaynak", "yontem"]).rename(columns={"yontem": "Yöntem"})
    tablo_ekle(belge, kaynak_tablosu, "Tablo: Kaynak türüne göre ortalamalar")

    senaryo_tablosu = metrik_tablosu(sonuclar, ["senaryo", "yontem"]).rename(
        columns={"senaryo": "Senaryo", "yontem": "Yöntem"})
    tablo_ekle(belge, senaryo_tablosu, "Tablo: Senaryolara göre ortalamalar")

    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "karsilastirma_ortalama_iou.png"), 14,
               "Şekil: Senaryolara göre ortalama IoU.")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "karsilastirma_basari_orani.png"), 14,
               "Şekil: Senaryolara göre başarı oranı (IoU ≥ 0,5).")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "karsilastirma_track_loss_yuzdesi.png"), 14,
               "Şekil: Senaryolara göre track-loss yüzdesi.")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "karsilastirma_fps_islem.png"), 14,
               "Şekil: Senaryolara göre işlem hızı.")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "basari_egrisi.png"), 11,
               "Şekil: Başarı eğrisi (tüm videolar).")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "hassasiyet_egrisi.png"), 11,
               "Şekil: Hassasiyet eğrisi (tüm videolar).")

    bolum_kcf_esigi(belge)

    paragraf(belge, f"CSRT ile KCF karşılaştırması: {YAZ} (Tablolara bakarak hangi izleyicinin "
                    "hangi senaryoda daha iyi olduğunu ve doğruluk-hız ödünleşimini yorumlayın.)")
    paragraf(belge, f"Kalman ve yeniden tespitin etkisi: {YAZ} (Hangi senaryolarda fark yarattı, "
                    "hangilerinde yaratmadı veya zarar verdi?)")
    paragraf(belge, f"Sentetik ve gerçek videolar arasındaki fark: {YAZ}")


def bolum_kcf_esigi(belge):
    """KCF kayıp eşiği deneyinin sonuçlarını ekler (kcf_esik_deneyi.py çıktısı)."""
    ozet_yolu = os.path.join(CIKTI_KLASORU, "kcf_esik_ozeti.csv")
    if not os.path.exists(ozet_yolu):
        return

    belge.add_heading("6.1 Ek deney: KCF kayıp eşiğinin etkisi", level=2)
    paragraf(belge,
             "Ana deneylerde KCF, görece kolay videolarda bile çok sayıda kareyi LOST olarak "
             "bildirmiştir. Bunun veri hazırlama sürecinden kaynaklanmadığını doğrulamak için "
             "KCF, OTB dizilerinin özgün JPEG kareleri üzerinde de çalıştırılmış ve aynı "
             "karelerde (örneğin David2'de 95. karede) kayıp bildirdiği görülmüştür. Neden, "
             "OpenCV KCF'nin filtre yanıtının tepe değeri detect_thresh = 0,5 eşiğinin "
             "altına düştüğünde başarısız sonucunu döndürmesidir; bu durumda model "
             "güncellenmez ve izleyici çoğunlukla toparlanamaz.")
    paragraf(belge,
             "Eşiğin etkisini ölçmek için tüm videolar yalın KCF ile (Kalman ve sıçrama "
             "denetimi olmadan) üç eşikte yeniden çalıştırılmıştır:")
    ozet = pd.read_csv(ozet_yolu)
    ozet = ozet.rename(columns={"esik": "detect_thresh", "ortalama_iou": "Ort. IoU",
                                "basari_orani": "Başarı oranı", "hassasiyet": "Hassasiyet",
                                "track_loss_yuzdesi": "Track-loss (%)",
                                "yanlis_takip_sayisi": "Yanlış takip (kare/video)"})
    tablo_ekle(belge, ozet, "Tablo: KCF kayıp eşiğine göre ortalamalar (tüm videolar)")
    resim_ekle(belge, os.path.join(GRAFIK_KLASORU, "kcf_esik_deneyi.png"), 16,
               "Şekil: KCF kayıp eşiğinin IoU, track-loss ve yanlış takip üzerindeki etkisi.")
    paragraf(belge,
             "Eşik düşürüldükçe ortalama IoU artmakta ve track-loss azalmaktadır; ancak eşik 0 "
             "iken izleyici hiçbir zaman kayıp bildirmediği için hedef görünmezken de takip "
             "sürmekte ve yanlış takip kareleri ortaya çıkmaktadır. Yani eşik, 'kaybettim' "
             "demek ile 'yanlış yeri takip etmek' arasındaki ödünleşimi belirler. Ana "
             "deneylerde karşılaştırmanın tarafsız olması için OpenCV'nin varsayılan değeri "
             "(0,5) kullanılmıştır.")
    paragraf(belge, f"{YAZ} (Bu ödünleşimi kendi uygulamanız açısından yorumlayın: bir "
                    "güvenlik uygulamasında hangisi daha zararlıdır?)")


def bolum_hata_analizi(belge, sonuclar):
    belge.add_heading("7. Hata Analizi", level=1)
    paragraf(belge,
             "Her senaryo için Kalman'sız yöntemlerden bir başarılı ve bir başarısız örnek "
             "kare aşağıda verilmiştir. Yeşil kutu ground-truth'u, kırmızı kutu izleyicinin "
             "sonucunu gösterir.")

    for kod in sorted(veri_seti_listesi.SENARYO_ACIKLAMALARI):
        senaryo = veri_seti_listesi.SENARYO_ACIKLAMALARI[kod]
        belge.add_heading(senaryo, level=2)

        # Bu senaryonun sayısal özeti
        secim = sonuclar[sonuclar["senaryo"] == senaryo]
        if len(secim) == 0:
            paragraf(belge, "Bu senaryo için sonuç yok.")
            continue
        ozet = secim.groupby("yontem", sort=False)[["ortalama_iou", "track_loss_yuzdesi",
                                                    "yanlis_takip_sayisi", "kayip_olay_sayisi",
                                                    "yeniden_tespit_sayisi"]].mean()
        cumleler = []
        for yontem, satir in ozet.iterrows():
            cumleler.append(f"{yontem}: ort. IoU {satir['ortalama_iou']:.3f}, track-loss "
                            f"%{satir['track_loss_yuzdesi']:.1f}, video başına ortalama "
                            f"{satir['kayip_olay_sayisi']:.1f} kayıp olayı")
        paragraf(belge, "Sayısal özet - " + "; ".join(cumleler) + ".")

        # En iyi ve en kötü video (Kalman'sız yöntemler arasında)
        temel = secim[secim["kalman"] == "kapalı"]
        en_iyi = temel.sort_values("ortalama_iou").iloc[-1]
        en_kotu = temel.sort_values("ortalama_iou").iloc[0]
        paragraf(belge,
                 f"En yüksek IoU: {en_iyi['video']} ({en_iyi['yontem']}, {en_iyi['ortalama_iou']:.3f}). "
                 f"En düşük IoU: {en_kotu['video']} ({en_kotu['yontem']}, {en_kotu['ortalama_iou']:.3f}).")

        resim_ekle(belge, os.path.join(ORNEK_KLASORU, f"{kod}_basarili.png"), 9,
                   f"Şekil: {kod} başarılı örnek.")
        resim_ekle(belge, os.path.join(ORNEK_KLASORU, f"{kod}_basarisiz.png"), 9,
                   f"Şekil: {kod} başarısız örnek.")
        paragraf(belge, f"Yorum: {YAZ} (Bu senaryoda hatanın nedeni nedir? İşlenmiş videoyu "
                        "izleyerek gözlemlerinizi yazın.)")

    belge.add_heading("Genel gözlemler", level=2)
    madde(belge, "KCF kutu boyutunu değiştirmez; hedefin ölçeği değiştiğinde IoU düşer.")
    madde(belge, "KCF'nin sık kayıp bildirmesinin ana nedeni varsayılan kayıp eşiğidir "
                 "(detect_thresh = 0,5; bkz. Bölüm 6.1).")
    madde(belge, "Kullanılan OpenCV sürümünde CSRT, hedefi bir kez kaybedince kendi başına "
                 "neredeyse hiç toparlanamamaktadır (bkz. Bölüm 3.6): ana deneydeki ve ön işleme "
                 "filtresi deneyindeki toplam 175 Kalman'sız CSRT koşusunun yalnızca birinde "
                 "kendiliğinden toparlanma görülmüştür.")
    madde(belge, "KCF, hedef kaybolduğu yere geri dönerse takibi kendiliğinden sürdürebilir; "
                 "hedef başka bir yerden dönerse yeniden tespit gerekir.")
    madde(belge, "Şablon eşleştirme hedefin ilk karedeki görünümünü kullanır; hedefin görünümü "
                 "veya ölçeği değiştiyse eşleşme skoru eşiğin altında kalabilir.")
    paragraf(belge, f"{YAZ} (Yukarıdaki maddeleri kendi sonuçlarınızla karşılaştırıp doğrulayın; "
                    "uymayanları çıkarın, yeni gözlemlerinizi ekleyin.)")


def bolum_sinirliliklar(belge):
    belge.add_heading("8. Sınırlılıklar", level=1)
    madde(belge, "Hız piksel/saniye cinsindendir; kamera kalibrasyonu ve derinlik bilgisi olmadan "
                 "gerçek hıza (m/s) çevrilemez.")
    madde(belge, "Yalnızca tek hedef takip edilir; çoklu hedef desteği yoktur.")
    madde(belge, "Hedef ilk karede elle seçilir; otomatik nesne tespiti yoktur.")
    madde(belge, "Kamera hareket ettiğinde ölçülen hız hedefin değil, hedefin görüntüdeki "
                 "hareketinin hızıdır (kamera hareketi ayrıştırılmaz).")
    madde(belge, "İzleyiciler hedefi yalnızca son konumunun yakınında arar; uzun süreli kapanma "
                 "veya kadrajdan çıkma sonrası toparlanma sınırlıdır.")
    madde(belge, "Yeniden tespit, ilk karedeki sabit bir şablona dayanır; dönme, ölçek ve "
                 "görünüm değişimlerine dayanıklı değildir.")
    madde(belge, "Kalman filtresi sabit hız varsayar; ani yön değişimlerinde tahmin hatalı olur.")
    madde(belge, "OTB dizilerinde fps bilinmediği için 30 fps kabul edilmiştir.")
    madde(belge, "Sentetik videolar gerçek sahnelerdeki şekil bozulması, bulanıklık ve gölge gibi "
                 "etkileri tam olarak yansıtmaz.")
    paragraf(belge, f"{YAZ} (Kendi çekimlerinizde karşılaştığınız ek sınırlılıklar.)")


def bolum_sonuc(belge):
    belge.add_heading("9. Sonuç", level=1)
    paragraf(belge,
             "Bu projede CSRT ve KCF izleyicilerini kullanan, rota, hız ve track-loss "
             "bilgilerini kaydeden, grafik arayüzlü bir takip modülü geliştirilmiş ve beş "
             "senaryoda ground-truth ile doğrulanmıştır.")
    paragraf(belge, f"{YAZ} (Ana bulgularınız: hangi izleyiciyi hangi durumda önerirsiniz? "
                    "Projeden ne öğrendiniz?)")
    paragraf(belge, "Gelecek çalışma önerileri:")
    madde(belge, "Kamera kalibrasyonu veya bilinen bir referans uzunlukla hızın gerçek birime çevrilmesi.")
    madde(belge, "Derin öğrenme tabanlı bir tespit modeliyle otomatik başlatma ve yeniden tespit.")
    madde(belge, "Çoklu hedef takibi.")
    madde(belge, f"{YAZ}")


def bolum_kaynakca(belge):
    belge.add_heading("Kaynakça", level=1)
    kaynaklar = [
        "[1] J. F. Henriques, R. Caseiro, P. Martins, J. Batista, \"High-Speed Tracking with "
        "Kernelized Correlation Filters\", IEEE Transactions on Pattern Analysis and Machine "
        f"Intelligence, 37(3), 583-596, 2015. {DOGRULA} (cilt/sayfa)",
        "[2] A. Lukežič, T. Vojíř, L. Čehovin Zajc, J. Matas, M. Kristan, \"Discriminative "
        "Correlation Filter with Channel and Spatial Reliability\", IEEE Conference on Computer "
        f"Vision and Pattern Recognition (CVPR), 2017. {DOGRULA} (sayfa numaraları)",
        "[3] Y. Wu, J. Lim, M.-H. Yang, \"Online Object Tracking: A Benchmark\", IEEE Conference "
        f"on Computer Vision and Pattern Recognition (CVPR), 2013. {DOGRULA} (sayfa numaraları)",
        "[4] Y. Wu, J. Lim, M.-H. Yang, \"Object Tracking Benchmark\", IEEE Transactions on "
        f"Pattern Analysis and Machine Intelligence, 37(9), 1834-1848, 2015. {DOGRULA} (cilt/sayfa)",
        "[5] R. E. Kalman, \"A New Approach to Linear Filtering and Prediction Problems\", "
        f"Journal of Basic Engineering (Transactions of the ASME), 82(1), 35-45, 1960. {DOGRULA} (cilt/sayfa)",
        "[6] D. S. Bolme, J. R. Beveridge, B. A. Draper, Y. M. Lui, \"Visual Object Tracking "
        "using Adaptive Correlation Filters\", IEEE Conference on Computer Vision and Pattern "
        f"Recognition (CVPR), 2010. {DOGRULA} (sayfa numaraları)",
        f"[7] OpenCV belgeleri, Tracking API (TrackerCSRT, TrackerKCF), https://docs.opencv.org {DOGRULA} "
        "(erişim tarihi ve tam bağlantı)",
    ]
    for kaynak in kaynaklar:
        paragraf(belge, kaynak)


def ek_video_sonuclari(belge, sonuclar):
    belge.add_heading("Ek: Video Bazında Sonuçlar", level=1)
    sutunlar = ["video", "yontem", "ortalama_iou", "ortalama_merkez_hatasi", "basari_orani",
                "hassasiyet", "track_loss_yuzdesi", "yanlis_takip_sayisi", "fps_islem"]
    tablo = sonuclar[sutunlar].copy()
    tablo.columns = ["Video", "Yöntem", "IoU", "Merkez h. (px)", "Başarı", "Hassasiyet",
                     "Loss (%)", "Yanlış", "kare/s"]
    tablo_ekle(belge, tablo, "Tablo: Her video ve yöntem için metrikler")


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def sonuclari_oku():
    """Deney sonuçlarını ve veri seti listesini okur; kaynak bilgisini ekler."""
    sonuc_yolu = os.path.join(CIKTI_KLASORU, "degerlendirme_sonuclari.csv")
    if not os.path.exists(sonuc_yolu):
        raise FileNotFoundError("Önce deneyleri çalıştırın: python deney_calistir.py")

    sonuclar = pd.read_csv(sonuc_yolu)
    liste = pd.DataFrame(veri_seti_listesi.liste_olustur())
    # deney_calistir.py artık kısa kaynak türünü de yazıyor; burada ayrıntılı
    # kaynak metni (ör. "OTB (Suv: ...)") liste.csv'den alınır
    sonuclar = sonuclar.drop(columns=["kaynak"], errors="ignore")
    sonuclar = sonuclar.merge(liste[["video", "kaynak"]], on="video", how="left")
    return sonuclar, liste


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    sonuclar, liste = sonuclari_oku()
    ornek_grafikler = ornek_grafikleri_uret(sonuclar)

    belge = Document()
    belge.styles["Normal"].font.name = "Calibri"
    belge.styles["Normal"].font.size = Pt(11)

    kapak(belge)
    bolum_ozet(belge, sonuclar)
    bolum_giris(belge)
    bolum_literatur(belge)
    bolum_yontem(belge, ornek_grafikler)
    if os.path.exists(GUI_EKRAN_GORUNTUSU):
        belge.add_heading("3.8 Grafik arayüz", level=2)
        paragraf(belge,
                 "Arayüz tek pencereden oluşur: solda video görüntüsü, ilerleme çubuğu ve ana "
                 "butonlar; sağda izleyici seçimi, anlık takip bilgileri ve kaydetme butonları; "
                 "altta durum çubuğu bulunur. Takip sırasında arayüzün donmaması için kareler "
                 "Tkinter'in after() zamanlayıcısıyla tek tek işlenir.")
        resim_ekle(belge, GUI_EKRAN_GORUNTUSU, 15, "Şekil: Grafik arayüz (takip sırasında).")
    bolum_deney_duzenegi(belge, liste)
    bolum_metrikler(belge)
    bolum_sonuclar(belge, sonuclar)
    bolum_hata_analizi(belge, sonuclar)
    bolum_sinirliliklar(belge)
    bolum_sonuc(belge)
    bolum_kaynakca(belge)
    ek_video_sonuclari(belge, sonuclar)

    os.makedirs(RAPOR_KLASORU, exist_ok=True)
    belge.save(RAPOR_YOLU)
    print(f"Rapor taslağı yazıldı: {RAPOR_YOLU}")


if __name__ == "__main__":
    main()
