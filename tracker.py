"""
tracker.py - Nesne takip (tracker) modülü
=========================================
Sorumlu: 2. kişi (tracker)

Amaç:
    OpenCV'nin CSRT ve KCF tracker'larını tek bir arayüzle oluşturmak,
    başlatmak ve her karede güncellemek. main.py bu modülü kullanarak
    tracker türünden bağımsız çalışır.

Notlar:
    - CSRT: daha doğru, daha yavaş.  KCF: daha hızlı, daha az doğru.
    - OpenCV sürümüne göre fabrika fonksiyonu cv2.TrackerCSRT_create() veya
      cv2.legacy.TrackerCSRT_create() olabilir; ikisi de denenmeli.
    - opencv-contrib-python gerektirir.
"""

import cv2  # noqa: F401  (gövdeler yazılınca kullanılacak)

DESTEKLENEN_TRACKERLAR = ("CSRT", "KCF")


def tracker_olustur(ad="CSRT"):
    """İstenen türde yeni bir OpenCV tracker nesnesi oluşturur.

    Girdi:
        ad (str): "CSRT" veya "KCF" (büyük/küçük harf duyarsız olabilir).

    Çıktı:
        tracker: OpenCV tracker nesnesi (cv2.Tracker).

    Hata:
        Desteklenmeyen bir ad verilirse ValueError fırlatılmalı.

    Örnek:
        >>> t = tracker_olustur("KCF")
    """
    # TODO (2. kişi): ada göre cv2.TrackerCSRT_create / cv2.TrackerKCF_create
    #                 (yoksa cv2.legacy.*) çağır.
    raise NotImplementedError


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
    # TODO (2. kişi): tracker.init(kare, bbox)
    raise NotImplementedError


def tracker_guncelle(tracker, kare):
    """Yeni karede hedefin konumunu günceller.

    Girdi:
        tracker: Başlatılmış tracker nesnesi.
        kare (numpy.ndarray): Yeni BGR kare.

    Çıktı:
        tuple: (basarili, bbox)
            - basarili (bool): Hedef bulunduysa True, kaybedildiyse False.
            - bbox (tuple | None): Başarılıysa (x, y, w, h) int; değilse None.

    Örnek:
        >>> basarili, bbox = tracker_guncelle(t, kare)
        >>> basarili, bbox
        (True, (415, 182, 64, 150))
        >>> tracker_guncelle(t, bos_kare)
        (False, None)
    """
    # TODO (2. kişi): tracker.update(kare) çağır, bbox'ı int tuple'a çevir.
    raise NotImplementedError
