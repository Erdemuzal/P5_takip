"""
dogrulama.py - Takip sonuçlarının ground-truth ile doğrulanması
===============================================================

Amaç:
    Tracker çıktısını ground-truth (GT) ile karşılaştırarak başarı
    metriklerini hesaplamak ve başarı / hassasiyet eğrilerini çizmek.

Dosya biçimleri (bkz. analiz.py / README):
    Takip CSV : frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
    GT CSV    : frame,x,y,w,h   (hedef görünmüyorsa x,y,w,h boş)

Değerlendirme kuralları (yalnızca GT satırı olan kareler değerlendirilir):
    GT var  + takip OK   -> IoU ve merkez hatası hesaplanır
    GT var  + takip LOST -> IoU = 0 sayılır; merkez hatası ortalamaya girmez
    GT boş  + takip LOST -> doğru davranış; IoU hesabına girmez
    GT boş  + takip OK   -> "yanlış takip" karesi olarak sayılır
    GT var  + takip OK ama IoU < 0.2 -> "kayma" karesi: tracker "buldum" diyor
                            ama kutu hedefin üzerinde değil (sessiz başarısızlık).
                            Bu kareler diğer metriklerde eskisi gibi "GT var + OK"
                            sayılır; kayma yalnızca ek bir sayaçtır.

Metrikler:
    IoU            = kesişim alanı / birleşim alanı            (0 .. 1)
    Merkez hatası  = iki kutunun merkezleri arasındaki uzaklık  (piksel)
    Başarı oranı   = IoU >= 0.5 olan karelerin oranı
    Hassasiyet     = merkez hatası <= 20 px olan karelerin oranı
    Kayma yüzdesi  = kayma karesi sayısı / GT'si dolu kare sayısı * 100
"""

import math

import matplotlib
matplotlib.use("Agg")   # grafikleri pencere açmadan dosyaya kaydet
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

IOU_ESIGI = 0.5           # başarı oranı için IoU eşiği
MERKEZ_ESIGI = 20         # hassasiyet için merkez hatası eşiği (piksel)

# Kayma eşiği: takip "OK" iken IoU bu değerin altındaysa kutu hedeften kaymış
# sayılır. 0.2 seçildi çünkü:
#   - Aynı boyuttaki iki kutu için IoU = 0.2, kutuların alanlarının yalnızca
#     üçte biri kadar örtüşmesi demektir; bu noktada kutu artık hedefi değil
#     büyük ölçüde arka planı içerir.
#   - Başarı ölçütü olan 0.5'in oldukça altındadır; böylece biraz kaymış ama
#     hâlâ hedefin üzerinde duran kutular (ör. ölçek hatası) "kayma" sayılmaz,
#     yalnızca açıkça yanlış yerdeki kutular sayılır.
#   - Kod tabanında örnek kare seçiminde de "kutu hedeften kaymış" için aynı
#     0.2 sınırı kullanılıyordu (deney_calistir.py).
KAYMA_IOU_ESIGI = 0.2

# Kare kategorileri (kare_karsilastir'in "durum" sütunu)
OK_DURUMLARI = ("eslesme", "kayma")             # GT var + takip OK
GT_DOLU_DURUMLARI = ("eslesme", "kayma", "kayip")  # GT var (takip OK veya LOST)


def iou(bbox1, bbox2):
    """İki kutu arasındaki Intersection over Union (IoU) değerini hesaplar.

    Girdi:
        bbox1 (tuple): (x, y, w, h)
        bbox2 (tuple): (x, y, w, h)

    Çıktı:
        float: 0.0 (hiç örtüşme yok) ile 1.0 (tam örtüşme) arası.

    Örnek:
        >>> iou((0, 0, 10, 10), (0, 0, 10, 10))
        1.0
        >>> iou((0, 0, 10, 10), (5, 0, 10, 10))   # kesişim 50, birleşim 150
        0.3333333333333333
    """
    x1, y1, w1, h1 = bbox1
    x2, y2, w2, h2 = bbox2

    # Kesişim dikdörtgeninin köşeleri
    sol = max(x1, x2)
    ust = max(y1, y2)
    sag = min(x1 + w1, x2 + w2)
    alt = min(y1 + h1, y2 + h2)

    # Kutular örtüşmüyorsa genişlik veya yükseklik negatif çıkar -> 0 al
    kesisim = max(0, sag - sol) * max(0, alt - ust)
    birlesim = w1 * h1 + w2 * h2 - kesisim

    if birlesim <= 0:
        return 0.0
    return kesisim / birlesim


def merkez_hatasi(bbox1, bbox2):
    """İki kutunun merkezleri arasındaki Öklid uzaklığını (piksel) hesaplar.

    Girdi:
        bbox1 (tuple): (x, y, w, h)
        bbox2 (tuple): (x, y, w, h)

    Çıktı:
        float: Merkezler arası mesafe (piksel).

    Örnek:
        >>> merkez_hatasi((0, 0, 10, 10), (3, 4, 10, 10))
        5.0
    """
    cx1 = bbox1[0] + bbox1[2] / 2
    cy1 = bbox1[1] + bbox1[3] / 2
    cx2 = bbox2[0] + bbox2[2] / 2
    cy2 = bbox2[1] + bbox2[3] / 2
    return math.hypot(cx1 - cx2, cy1 - cy2)


def kare_karsilastir(takip_csv_yolu, gt_csv_yolu):
    """Takip ve GT dosyalarını kare kare karşılaştırır.

    Çıktı:
        pandas.DataFrame: GT'si olan her kare için bir satır. Sütunlar:
            - "frame"
            - "durum": "eslesme" (GT var + OK, IoU >= 0.2),
                       "kayma" (GT var + OK ama IoU < 0.2),
                       "kayip" (GT var + LOST),
                       "dogru_kayip" (GT boş + LOST), "yanlis_takip" (GT boş + OK)
            - "iou": eslesme/kayma için hesaplanan değer, kayip için 0, diğerleri boş
            - "merkez_hatasi": yalnızca eslesme/kayma için dolu
    """
    takip = pd.read_csv(takip_csv_yolu)
    gt = pd.read_csv(gt_csv_yolu)

    # İki tabloyu kare numarası üzerinden birleştir (yalnızca ortak kareler)
    birlesik = pd.merge(gt, takip, on="frame", suffixes=("_gt", ""))

    satirlar = []
    for _, satir in birlesik.iterrows():
        gt_var = not pd.isna(satir["x_gt"])
        takip_ok = satir["status"] == "OK"

        if gt_var and takip_ok:
            gt_kutu = (satir["x_gt"], satir["y_gt"], satir["w_gt"], satir["h_gt"])
            takip_kutu = (satir["x"], satir["y"], satir["w"], satir["h"])
            deger = iou(gt_kutu, takip_kutu)
            durum = "kayma" if deger < KAYMA_IOU_ESIGI else "eslesme"
            satirlar.append({"frame": int(satir["frame"]), "durum": durum,
                             "iou": deger,
                             "merkez_hatasi": merkez_hatasi(gt_kutu, takip_kutu)})
        elif gt_var and not takip_ok:
            satirlar.append({"frame": int(satir["frame"]), "durum": "kayip",
                             "iou": 0.0, "merkez_hatasi": None})
        elif not gt_var and not takip_ok:
            satirlar.append({"frame": int(satir["frame"]), "durum": "dogru_kayip",
                             "iou": None, "merkez_hatasi": None})
        else:
            satirlar.append({"frame": int(satir["frame"]), "durum": "yanlis_takip",
                             "iou": None, "merkez_hatasi": None})

    return pd.DataFrame(satirlar, columns=["frame", "durum", "iou", "merkez_hatasi"])


def degerlendir(takip_csv_yolu, gt_csv_yolu, fps_islem=None):
    """Takip sonucunu ground-truth ile karşılaştırıp özet metrikleri döndürür.

    Girdi:
        takip_csv_yolu (str): Tracker çıktısı CSV (ortak format).
        gt_csv_yolu (str): Ground-truth CSV (frame,x,y,w,h).
        fps_islem (float | None): Takibin saniyede işlediği kare sayısı
            (takip sırasında ölçülür; verilirse sonuca aynen eklenir).

    Çıktı:
        dict:
            - "ortalama_iou" (float): GT'si olan karelerde ortalama IoU
              (takibin kayıp olduğu kareler 0 sayılır)
            - "ortalama_merkez_hatasi" (float): GT var + OK karelerde ortalama
              merkez hatası (piksel)
            - "basari_orani" (float): IoU >= 0.5 olan GT'li karelerin oranı (0..1)
            - "hassasiyet" (float): merkez hatası <= 20 px olan GT'li karelerin
              oranı (0..1); kayıp kareler başarısız sayılır
            - "track_loss_yuzdesi" (float): LOST kare sayısı / toplam kare * 100
            - "yanlis_takip_sayisi" (int): GT boşken takibin OK dediği kare sayısı
            - "kayma_yuzdesi" (float): GT varken takibin OK dediği ama IoU'nun
              0.2'nin altında kaldığı karelerin, GT'si dolu karelere oranı (%)
            - "fps_islem" (float | None): saniyede işlenen kare sayısı

    Örnek:
        >>> degerlendir("ciktilar/S1_normal_01_CSRT.csv", "ground_truth/S1_normal_01_gt.csv")
        {'ortalama_iou': 0.91, 'ortalama_merkez_hatasi': 2.4, 'basari_orani': 1.0,
         'hassasiyet': 1.0, 'track_loss_yuzdesi': 0.0, 'yanlis_takip_sayisi': 0,
         'kayma_yuzdesi': 0.0, 'fps_islem': None}
    """
    kareler = kare_karsilastir(takip_csv_yolu, gt_csv_yolu)

    # GT'nin dolu olduğu kareler. Kayma kareleri de takip OK olduğu için eski
    # metriklerde "GT var + OK" sayılır; böylece eski sonuçlar değişmez.
    gt_li = kareler[kareler["durum"].isin(GT_DOLU_DURUMLARI)]
    eslesen = kareler[kareler["durum"].isin(OK_DURUMLARI)]
    gt_li_sayisi = len(gt_li)

    if gt_li_sayisi > 0:
        ortalama_iou = float(gt_li["iou"].mean())
        basari_orani = float((gt_li["iou"] >= IOU_ESIGI).sum() / gt_li_sayisi)
        # Kayıp karelerde merkez hatası yoktur; bu kareler başarısız sayılır
        hassasiyet = float((eslesen["merkez_hatasi"] <= MERKEZ_ESIGI).sum() / gt_li_sayisi)
    else:
        ortalama_iou = basari_orani = hassasiyet = 0.0

    kayma_sayisi = int((kareler["durum"] == "kayma").sum())
    kayma_yuzdesi = 100 * kayma_sayisi / gt_li_sayisi if gt_li_sayisi > 0 else 0.0

    ortalama_hata = float(eslesen["merkez_hatasi"].mean()) if len(eslesen) > 0 else float("nan")

    # Track-loss yüzdesi tüm takip tablosu üzerinden hesaplanır
    takip = pd.read_csv(takip_csv_yolu)
    lost_sayisi = int((takip["status"] == "LOST").sum())
    track_loss = 100 * lost_sayisi / len(takip) if len(takip) > 0 else 0.0

    return {
        "ortalama_iou": round(ortalama_iou, 4),
        "ortalama_merkez_hatasi": round(ortalama_hata, 2),
        "basari_orani": round(basari_orani, 4),
        "hassasiyet": round(hassasiyet, 4),
        "track_loss_yuzdesi": round(track_loss, 2),
        "yanlis_takip_sayisi": int((kareler["durum"] == "yanlis_takip").sum()),
        "kayma_yuzdesi": round(kayma_yuzdesi, 2),
        "fps_islem": None if fps_islem is None else round(fps_islem, 1),
    }


# ---------------------------------------------------------------------------
# Başarı ve hassasiyet eğrileri
# ---------------------------------------------------------------------------

def basari_egrisi(iou_degerleri):
    """Başarı eğrisini hesaplar: her IoU eşiği için başarılı kare oranı.

    Girdi:
        iou_degerleri (list[float]): GT'li karelerin IoU değerleri
            (kayıp kareler 0 olarak verilmelidir).

    Çıktı:
        tuple: (esikler, oranlar, auc)
            - esikler (numpy.ndarray): 0'dan 1'e IoU eşikleri
            - oranlar (numpy.ndarray): IoU > eşik olan karelerin oranı
            - auc (float): eğrinin altında kalan alan (oranların ortalaması)

    Örnek:
        >>> esikler, oranlar, auc = basari_egrisi([1.0, 1.0, 0.0, 0.0])
        >>> round(auc, 2)
        0.5
    """
    degerler = np.asarray(iou_degerleri, dtype=float)
    esikler = np.linspace(0, 1, 101)
    if len(degerler) == 0:
        return esikler, np.zeros_like(esikler), 0.0

    oranlar = np.array([(degerler > esik).mean() for esik in esikler])
    return esikler, oranlar, float(oranlar.mean())


def hassasiyet_egrisi(merkez_hatalari):
    """Hassasiyet eğrisini hesaplar: her piksel eşiği için başarılı kare oranı.

    Girdi:
        merkez_hatalari (list[float]): GT'li karelerin merkez hataları
            (kayıp kareler için sonsuz - float("inf") - verilmelidir).

    Çıktı:
        tuple: (esikler, oranlar)
            - esikler (numpy.ndarray): 0'dan 50 piksele eşikler
            - oranlar (numpy.ndarray): merkez hatası <= eşik olan karelerin oranı
    """
    degerler = np.asarray(merkez_hatalari, dtype=float)
    esikler = np.arange(0, 51)
    if len(degerler) == 0:
        return esikler, np.zeros(len(esikler))

    oranlar = np.array([(degerler <= esik).mean() for esik in esikler])
    return esikler, oranlar


def basari_grafigi(iou_gruplari, yol, baslik="Başarı eğrisi"):
    """Birden fazla yöntemin başarı eğrisini aynı grafikte çizer.

    Girdi:
        iou_gruplari (dict): {"CSRT": [iou değerleri], "KCF": [...], ...}
        yol (str): PNG dosya yolu.
        baslik (str): Grafik başlığı.
    """
    fig, ax = plt.subplots(figsize=(7, 5))
    for ad, degerler in iou_gruplari.items():
        esikler, oranlar, auc = basari_egrisi(degerler)
        ax.plot(esikler, oranlar, linewidth=2, label=f"{ad} (AUC = {auc:.3f})")

    ax.set_xlabel("IoU eşiği")
    ax.set_ylabel("Başarı oranı")
    ax.set_title(baslik)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)


def hassasiyet_grafigi(hata_gruplari, yol, baslik="Hassasiyet eğrisi"):
    """Birden fazla yöntemin hassasiyet eğrisini aynı grafikte çizer.

    Girdi:
        hata_gruplari (dict): {"CSRT": [merkez hataları], "KCF": [...], ...}
        yol (str): PNG dosya yolu.
        baslik (str): Grafik başlığı.
    """
    fig, ax = plt.subplots(figsize=(7, 5))
    for ad, degerler in hata_gruplari.items():
        esikler, oranlar = hassasiyet_egrisi(degerler)
        ax.plot(esikler, oranlar, linewidth=2,
                label=f"{ad} ({MERKEZ_ESIGI} px: {oranlar[MERKEZ_ESIGI]:.3f})")

    ax.axvline(MERKEZ_ESIGI, color="gray", linestyle="--", linewidth=1)
    ax.set_xlabel("Merkez hatası eşiği (piksel)")
    ax.set_ylabel("Hassasiyet")
    ax.set_title(baslik)
    ax.set_xlim(0, 50)
    ax.set_ylim(0, 1.02)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(yol, dpi=120)
    plt.close(fig)
