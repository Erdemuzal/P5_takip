"""
tracker.py - Nesne takip (tracker) modülü
=========================================

Amaç:
    OpenCV'nin CSRT ve KCF tracker'larını tek bir arayüzle oluşturmak,
    başlatmak ve her karede güncellemek. Diğer modüller bu dosyayı kullanarak
    tracker türünden bağımsız çalışır.

Notlar:
    - CSRT: daha doğru, daha yavaş.  KCF: daha hızlı, daha az doğru.
    - OpenCV sürümüne göre fabrika fonksiyonu cv2.TrackerCSRT_create() veya
      cv2.legacy.TrackerCSRT_create() olabilir; önce cv2, sonra cv2.legacy denenir.
    - opencv-contrib-python gerektirir.
"""

import math

import cv2

DESTEKLENEN_TRACKERLAR = ("CSRT", "KCF")


def tracker_olustur(ad="CSRT"):
    """İstenen türde yeni bir OpenCV tracker nesnesi oluşturur.

    Girdi:
        ad (str): "CSRT" veya "KCF" (büyük/küçük harf fark etmez).

    Çıktı:
        tracker: OpenCV tracker nesnesi (cv2.Tracker).

    Hata:
        Desteklenmeyen bir ad verilirse ValueError fırlatılır.

    Örnek:
        >>> t = tracker_olustur("KCF")
    """
    ad = ad.upper()
    if ad not in DESTEKLENEN_TRACKERLAR:
        raise ValueError(f"Desteklenmeyen tracker: {ad}. Seçenekler: {DESTEKLENEN_TRACKERLAR}")

    # Fabrika fonksiyonunun adı: "TrackerCSRT_create" veya "TrackerKCF_create"
    fabrika_adi = f"Tracker{ad}_create"

    # 1) Önce yeni arayüzü (cv2.*) dene
    if hasattr(cv2, fabrika_adi):
        return getattr(cv2, fabrika_adi)()

    # 2) Yoksa eski arayüzü (cv2.legacy.*) dene
    if hasattr(cv2, "legacy") and hasattr(cv2.legacy, fabrika_adi):
        return getattr(cv2.legacy, fabrika_adi)()

    raise RuntimeError(
        f"{ad} tracker bulunamadı. 'opencv-contrib-python' paketinin kurulu "
        "olduğundan emin olun (opencv-python ile birlikte kurulmamalı)."
    )


def tracker_baslat(tracker, kare, bbox):
    """Tracker'ı ilk kare ve seçilen ROI ile başlatır.

    Girdi:
        tracker: tracker_olustur() ile oluşturulmuş nesne.
        kare (numpy.ndarray): ROI'nin seçildiği BGR kare.
        bbox (tuple): (x, y, w, h) - roi_sec() çıktısı.

    Çıktı:
        None

    Örnek:
        >>> tracker_baslat(t, kare, (412, 180, 64, 150))
    """
    x, y, w, h = bbox
    tracker.init(kare, (int(x), int(y), int(w), int(h)))


def bbox_sinirla(bbox, genislik, yukseklik):
    """Kutuyu kare sınırları içine kırpar; kutu geçersizse None döndürür.

    Geçersiz sayılan durumlar:
        - Genişlik veya yükseklik sıfır / negatif
        - Değerlerden biri NaN veya sonsuz
        - Kutu tamamen karenin dışında

    Girdi:
        bbox (tuple): (x, y, w, h) - ondalıklı olabilir.
        genislik (int), yukseklik (int): Karenin boyutları (piksel).

    Çıktı:
        tuple | None: Kırpılmış (x, y, w, h) int kutu veya None.

    Örnek:
        >>> bbox_sinirla((-10, 20, 50, 40), 640, 480)   # soldan 10 px taşıyor
        (0, 20, 40, 40)
        >>> bbox_sinirla((700, 20, 50, 40), 640, 480) is None   # tamamen dışarıda
        True
    """
    x, y, w, h = bbox

    # Sayı olmayan (NaN / sonsuz) değerleri ele
    for deger in (x, y, w, h):
        if not math.isfinite(deger):
            return None

    if w <= 0 or h <= 0:
        return None

    # Kutunun köşelerini kare sınırlarına kırp
    sol = max(0, int(round(x)))
    ust = max(0, int(round(y)))
    sag = min(genislik, int(round(x + w)))
    alt = min(yukseklik, int(round(y + h)))

    # Kırpma sonrası alan kalmadıysa kutu tamamen dışarıdadır
    if sag <= sol or alt <= ust:
        return None

    return (sol, ust, sag - sol, alt - ust)


def tracker_guncelle(tracker, kare):
    """Yeni karede hedefin konumunu günceller.

    Girdi:
        tracker: Başlatılmış tracker nesnesi.
        kare (numpy.ndarray): Yeni BGR kare.

    Çıktı:
        tuple: (basarili, bbox)
            - basarili (bool): Hedef bulunduysa True, kaybedildiyse False.
            - bbox (tuple | None): Başarılıysa (x, y, w, h) int; değilse None.
              Kutu kare sınırlarına kırpılır; geçersiz kutu "kayıp" sayılır.

    Örnek:
        >>> basarili, bbox = tracker_guncelle(t, kare)
        >>> basarili, bbox
        (True, (415, 182, 64, 150))
        >>> tracker_guncelle(t, bos_kare)
        (False, None)
    """
    basarili, ham_bbox = tracker.update(kare)
    if not basarili:
        return (False, None)

    yukseklik, genislik = kare.shape[:2]
    bbox = bbox_sinirla(ham_bbox, genislik, yukseklik)
    if bbox is None:
        return (False, None)

    return (True, bbox)
