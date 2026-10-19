"""
video_giris.py - Video girişi ve ROI seçimi
============================================
Sorumlu: 1. kişi (video girişi / ROI / altyapı)

Amaç:
    Video dosyasını açmak, temel bilgilerini (fps, çözünürlük, kare sayısı,
    süre) okumak ve kullanıcının takip edilecek hedefi fare ile seçmesini
    (ROI - Region of Interest) sağlamak.

Bağımlılıklar: cv2 (opencv-contrib-python)
"""

import cv2  # noqa: F401  (gövdeler yazılınca kullanılacak)


def video_bilgisi_oku(video_yolu):
    """Video dosyasının temel bilgilerini okur.

    Girdi:
        video_yolu (str): Video dosyasının yolu, örn. "videolar/yaya1.mp4".

    Çıktı:
        dict: Aşağıdaki anahtarları içerir
            - "fps"        (float): Saniyedeki kare sayısı
            - "genislik"   (int):   Kare genişliği (piksel)
            - "yukseklik"  (int):   Kare yüksekliği (piksel)
            - "kare_sayisi"(int):   Toplam kare sayısı
            - "sure_s"     (float): Video süresi (saniye) = kare_sayisi / fps

    Hata:
        Video açılamazsa anlamlı bir hata (örn. IOError) fırlatılmalı.

    Örnek:
        >>> bilgi = video_bilgisi_oku("videolar/yaya1.mp4")
        >>> bilgi
        {'fps': 30.0, 'genislik': 1280, 'yukseklik': 720,
         'kare_sayisi': 900, 'sure_s': 30.0}
    """
    # TODO (1. kişi): cv2.VideoCapture ile aç, CAP_PROP_* değerlerini oku,
    #                 sözlüğü oluştur, capture'ı release et.
    raise NotImplementedError


def roi_sec(kare):
    """Kullanıcının verilen kare üzerinde takip edilecek bölgeyi seçmesini sağlar.

    cv2.selectROI kullanılacak (fare ile dikdörtgen çiz, ENTER/SPACE ile onayla,
    c ile iptal).

    Girdi:
        kare (numpy.ndarray): BGR formatında görüntü (H x W x 3).

    Çıktı:
        tuple: (x, y, w, h) - int; x, y sol üst köşe, w, h genişlik/yükseklik.
               Seçim iptal edilirse (0, 0, 0, 0) döner.

    Örnek:
        >>> ok, kare = cap.read()
        >>> bbox = roi_sec(kare)
        >>> bbox
        (412, 180, 64, 150)
    """
    # TODO (1. kişi): cv2.selectROI("ROI Sec", kare, showCrosshair=True,
    #                 fromCenter=False) çağır, pencereyi kapat, int tuple döndür.
    raise NotImplementedError
