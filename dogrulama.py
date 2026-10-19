"""
dogrulama.py - Test veri seti ve doğrulama
==========================================
Sorumlu: 5. kişi (test veri seti ve doğrulama)

Amaç:
    Tracker çıktısını elle etiketlenmiş ground-truth (GT) ile karşılaştırarak
    IoU, merkez hatası ve track-loss yüzdesi metriklerini hesaplamak.

Dosya formatları (bkz. analiz.py / README):
    Takip CSV : frame,time_s,x,y,w,h,cx,cy,speed_px_s,status
    GT CSV    : frame,x,y,w,h
"""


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
    # TODO (5. kişi): kesişim dikdörtgenini bul, alan(kesişim) / alan(birleşim).
    raise NotImplementedError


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
    # TODO (5. kişi): cx = x + w/2, cy = y + h/2; sqrt(dx^2 + dy^2).
    raise NotImplementedError


def degerlendir(takip_csv_yolu, gt_csv_yolu):
    """Takip sonucunu ground-truth ile karşılaştırıp özet metrikleri döndürür.

    Girdi:
        takip_csv_yolu (str): Tracker çıktısı CSV (ortak format).
        gt_csv_yolu (str): Ground-truth CSV (frame,x,y,w,h).

    Çıktı:
        dict:
            - "ortalama_iou" (float): GT'si olan OK karelerde ortalama IoU
            - "ortalama_merkez_hatasi" (float): Aynı karelerde ortalama
              merkez hatası (piksel)
            - "track_loss_yuzdesi" (float): LOST kare sayısı / toplam kare * 100

    Örnek:
        >>> degerlendir("ciktilar/yaya1_csrt.csv", "ground_truth/yaya1_gt.csv")
        {'ortalama_iou': 0.71, 'ortalama_merkez_hatasi': 8.4,
         'track_loss_yuzdesi': 3.2}
    """
    # TODO (5. kişi): iki CSV'yi pandas ile oku, frame üzerinden birleştir,
    #                 iou / merkez_hatasi uygula, ortalamaları hesapla.
    raise NotImplementedError
