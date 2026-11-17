"""
video_giris.py - Video girişi ve ROI seçimi
============================================

Amaç:
    Video dosyasını açmak, temel bilgilerini (fps, çözünürlük, kare sayısı,
    süre) okumak ve kullanıcının takip edilecek hedefi fare ile seçmesini
    (ROI - Region of Interest, ilgi bölgesi) sağlamak.

Bağımlılıklar: cv2 (opencv-contrib-python)
"""

import cv2

# Bazı videolarda FPS bilgisi dosyaya yazılmamış olur ve 0 okunur.
# Bu durumda sıfıra bölme hatası olmaması için bu değer kullanılır.
VARSAYILAN_FPS = 30.0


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
        Video açılamazsa IOError fırlatılır.

    Örnek:
        >>> bilgi = video_bilgisi_oku("videolar/yaya1.mp4")
        >>> bilgi
        {'fps': 30.0, 'genislik': 1280, 'yukseklik': 720,
         'kare_sayisi': 900, 'sure_s': 30.0}
    """
    cap = cv2.VideoCapture(str(video_yolu))
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {video_yolu}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    genislik = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    yukseklik = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    kare_sayisi = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # FPS okunamadıysa (0, negatif veya NaN) güvenli varsayılanı kullan.
    # (fps != fps) kontrolü NaN değerini yakalar.
    if fps is None or fps <= 0 or fps != fps:
        print(f"UYARI: FPS okunamadı, varsayılan {VARSAYILAN_FPS} kullanılıyor: {video_yolu}")
        fps = VARSAYILAN_FPS

    # Kare sayısı okunamadıysa kareleri tek tek sayarız (yavaş ama güvenli).
    if kare_sayisi <= 0:
        kare_sayisi = 0
        while True:
            okundu, _ = cap.read()
            if not okundu:
                break
            kare_sayisi += 1

    cap.release()

    return {
        "fps": float(fps),
        "genislik": genislik,
        "yukseklik": yukseklik,
        "kare_sayisi": kare_sayisi,
        "sure_s": kare_sayisi / fps,
    }


def roi_sec(kare):
    """Kullanıcının verilen kare üzerinde takip edilecek bölgeyi seçmesini sağlar.

    cv2.selectROI kullanılır (fare ile dikdörtgen çiz, ENTER/SPACE ile onayla,
    c ile iptal). Bu fonksiyon komut satırı modunda kullanılır; grafik
    arayüzde ROI doğrudan Tkinter tuvali üzerinde seçilir (bkz. gui.py).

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
    pencere_adi = "ROI Sec - fare ile kutu ciz, ENTER ile onayla"
    x, y, w, h = cv2.selectROI(pencere_adi, kare, showCrosshair=True, fromCenter=False)
    cv2.destroyWindow(pencere_adi)
    return (int(x), int(y), int(w), int(h))
