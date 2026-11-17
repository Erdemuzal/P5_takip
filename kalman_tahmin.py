"""
kalman_tahmin.py - Kalman filtresi ile konum tahmini ve yeniden tespit
======================================================================

Amaç (gelişmiş özellik, varsayılan olarak KAPALI):
    1) cv2.KalmanFilter ile hedef merkezinin bir sonraki konumunu tahmin etmek.
       Tracker hedefi kaybettiğinde kısa bir süre bu tahmin ekranda gösterilir.
    2) Kayıp sırasında, ilk karede alınan hedef şablonunu (template)
       cv2.matchTemplate ile tahmin edilen konumun çevresinde aramak.
       Benzerlik skoru eşiği aşarsa tracker o konumda yeniden başlatılır.

Kalman modeli (sabit hız modeli):
    Durum   : [cx, cy, vx, vy]   (merkez konumu ve kare başına hız)
    Ölçüm   : [cx, cy]           (tracker'ın verdiği merkez)
    Geçiş   : cx' = cx + vx,  cy' = cy + vy,  hız sabit kabul edilir
"""

import cv2
import numpy as np

# Şablon eşleşmesinin "hedef bulundu" sayılması için gereken en düşük skor
# (TM_CCOEFF_NORMED skoru -1 ile 1 arasındadır; 1 = birebir aynı).
ESLESME_ESIGI = 0.65

# Kayıptan sonra Kalman tahmininin kaç kare boyunca çizileceği.
# Daha uzun sürede sabit hız varsayımı güvenilir olmaz.
TAHMIN_PENCERESI = 30


def kalman_olustur(cx, cy):
    """Verilen merkezden başlayan bir Kalman filtresi oluşturur.

    Girdi:
        cx, cy (float): Hedefin ilk merkez konumu.

    Çıktı:
        cv2.KalmanFilter: 4 durumlu (cx, cy, vx, vy), 2 ölçümlü filtre.
    """
    kf = cv2.KalmanFilter(4, 2)

    # Geçiş matrisi: yeni konum = eski konum + hız
    kf.transitionMatrix = np.array([[1, 0, 1, 0],
                                    [0, 1, 0, 1],
                                    [0, 0, 1, 0],
                                    [0, 0, 0, 1]], dtype=np.float32)

    # Ölçüm matrisi: yalnızca konumu (cx, cy) ölçüyoruz
    kf.measurementMatrix = np.array([[1, 0, 0, 0],
                                     [0, 1, 0, 0]], dtype=np.float32)

    kf.processNoiseCov = np.eye(4, dtype=np.float32) * 1e-2      # model belirsizliği
    kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 1e-1  # ölçüm gürültüsü
    kf.errorCovPost = np.eye(4, dtype=np.float32)

    # Başlangıç durumu: verilen merkez, hız sıfır
    kf.statePost = np.array([[cx], [cy], [0], [0]], dtype=np.float32)
    return kf


def kalman_tahmin(kf):
    """Filtreyi bir kare ilerletir ve tahmin edilen merkezi döndürür.

    Çıktı:
        tuple: (cx, cy) float - tahmin edilen merkez.
    """
    tahmin = kf.predict()
    return (float(tahmin[0, 0]), float(tahmin[1, 0]))


def kalman_duzelt(kf, cx, cy):
    """Filtreyi tracker'dan gelen gerçek ölçümle düzeltir (günceller)."""
    olcum = np.array([[cx], [cy]], dtype=np.float32)
    kf.correct(olcum)


def sablonla_ara(kare, sablon, merkez, yaricap):
    """Hedef şablonunu, verilen merkezin çevresindeki bölgede arar.

    Girdi:
        kare (numpy.ndarray): BGR kare.
        sablon (numpy.ndarray): İlk karede kesilen hedef görüntüsü (BGR).
        merkez (tuple): (cx, cy) - aramanın yapılacağı bölgenin merkezi.
        yaricap (float): Arama bölgesinin yarı kenar uzunluğu (piksel).

    Çıktı:
        tuple: (skor, bbox)
            - skor (float): En iyi eşleşme skoru (-1 .. 1).
            - bbox (tuple | None): En iyi eşleşmenin (x, y, w, h) kutusu;
              arama bölgesi şablondan küçükse None.

    Örnek:
        >>> skor, bbox = sablonla_ara(kare, sablon, (320, 240), 100)
        >>> skor > ESLESME_ESIGI
        True
    """
    kare_h, kare_w = kare.shape[:2]
    sablon_h, sablon_w = sablon.shape[:2]

    # Merkez kare dışına çıktıysa içeri çek (hedef kenardan geri dönebilir)
    cx = min(max(merkez[0], 0), kare_w)
    cy = min(max(merkez[1], 0), kare_h)

    # Arama bölgesinin sınırları (kare içine kırpılmış)
    sol = int(max(0, cx - yaricap))
    ust = int(max(0, cy - yaricap))
    sag = int(min(kare_w, cx + yaricap))
    alt = int(min(kare_h, cy + yaricap))

    # Bölge şablondan küçükse arama yapılamaz
    if sag - sol < sablon_w or alt - ust < sablon_h:
        return (-1.0, None)

    # Gri tonlamada arama hem hızlıdır hem de renk değişimlerinden az etkilenir
    bolge_gri = cv2.cvtColor(kare[ust:alt, sol:sag], cv2.COLOR_BGR2GRAY)
    sablon_gri = cv2.cvtColor(sablon, cv2.COLOR_BGR2GRAY)

    sonuc = cv2.matchTemplate(bolge_gri, sablon_gri, cv2.TM_CCOEFF_NORMED)
    _, en_iyi_skor, _, en_iyi_konum = cv2.minMaxLoc(sonuc)

    # Konum arama bölgesine göredir; kare koordinatına çevir
    x = sol + en_iyi_konum[0]
    y = ust + en_iyi_konum[1]
    return (float(en_iyi_skor), (x, y, sablon_w, sablon_h))
