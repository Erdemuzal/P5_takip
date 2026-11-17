"""
analiz.py - Rota, hız ve track-loss analizi
===========================================

Amaç:
    Her kare için tracker sonucundan ortak formattaki CSV satırını üretmek,
    piksel tabanlı hızı hesaplamak, hedefin kaybolduğu / tekrar bulunduğu
    anları (track-loss olayları) tespit etmek ve özet istatistik çıkarmak.

ORTAK VERİ FORMATI
------------------
CSV, her satır bir kare. Sütunlar:

    frame,time_s,x,y,w,h,cx,cy,speed_px_s,status

- time_s     = frame / fps
- x, y       = bbox sol üst köşe;  cx = x + w/2,  cy = y + h/2
- speed_px_s = ardışık iki OK karedeki merkez mesafesi / süre
               (ilk karede ve LOST sonrası ilk OK karede boş)
- status     = "OK" veya "LOST"; LOST satırlarında sayısal sütunlar boş
               (frame ve time_s her zaman dolu)

Ground-truth dosyaları (ground_truth/ klasörü):

    frame,x,y,w,h      (hedef görünmüyorsa x,y,w,h boş bırakılır)

NOT: Kamera kalibre edilmediği için hız fiziksel birimde (m/s) değil,
piksel/saniye cinsindendir.
"""

import math

import pandas as pd

SUTUNLAR = ["frame", "time_s", "x", "y", "w", "h", "cx", "cy", "speed_px_s", "status"]


def kayit_olustur(frame, fps, bbox, onceki_kayit):
    """Bir kare için ortak formatta (10 sütunlu) kayıt satırı oluşturur.

    Girdi:
        frame (int): Kare numarası (0'dan başlar).
        fps (float): Videonun fps değeri.
        bbox (tuple | None): (x, y, w, h); tracker başarısızsa None.
        onceki_kayit (dict | None): Bir önceki karenin kaydı; ilk karede None.

    Çıktı:
        dict: SUTUNLAR anahtarlarına sahip sözlük.
            - bbox None ise status="LOST", x..speed_px_s None.
            - Önceki kayıt yoksa veya LOST ise speed_px_s None.

    Örnek:
        >>> k0 = kayit_olustur(0, 30.0, (100, 50, 40, 80), None)
        >>> k0
        {'frame': 0, 'time_s': 0.0, 'x': 100, 'y': 50, 'w': 40, 'h': 80,
         'cx': 120.0, 'cy': 90.0, 'speed_px_s': None, 'status': 'OK'}
        >>> k1 = kayit_olustur(1, 30.0, (103, 54, 40, 80), k0)
        >>> k1["speed_px_s"]   # sqrt(3^2 + 4^2) / (1/30) = 150.0
        150.0
    """
    zaman = round(frame / fps, 4)

    # Hedef kayıpsa: sadece kare numarası, zaman ve durum dolu olur
    if bbox is None:
        return {
            "frame": frame, "time_s": zaman,
            "x": None, "y": None, "w": None, "h": None,
            "cx": None, "cy": None, "speed_px_s": None, "status": "LOST",
        }

    x, y, w, h = bbox
    cx = x + w / 2
    cy = y + h / 2

    # Hız yalnızca bir önceki kare de OK ise hesaplanabilir
    hiz = None
    if onceki_kayit is not None and onceki_kayit["status"] == "OK":
        mesafe = math.hypot(cx - onceki_kayit["cx"], cy - onceki_kayit["cy"])
        gecen_sure = (frame - onceki_kayit["frame"]) / fps
        if gecen_sure > 0:
            hiz = round(mesafe / gecen_sure, 2)

    return {
        "frame": frame, "time_s": zaman,
        "x": int(x), "y": int(y), "w": int(w), "h": int(h),
        "cx": cx, "cy": cy, "speed_px_s": hiz, "status": "OK",
    }


def kayip_olaylari(df):
    """Takip tablosundaki OK->LOST ve LOST->OK geçişlerini bulur.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu (status sütunu var).

    Çıktı:
        list[dict]: Her geçiş için bir sözlük:
            - "frame"  (int):   Geçişin olduğu kare
            - "time_s" (float): Geçişin zamanı
            - "olay"   (str):   "kayıp" (OK->LOST) veya "yeniden görünme" (LOST->OK)
            - "aciklama" (str): "OK->LOST" veya "LOST->OK"

    Örnek:
        >>> kayip_olaylari(df)
        [{'frame': 120, 'time_s': 4.0, 'olay': 'kayıp', 'aciklama': 'OK->LOST'},
         {'frame': 150, 'time_s': 5.0, 'olay': 'yeniden görünme', 'aciklama': 'LOST->OK'}]
    """
    olaylar = []
    onceki_durum = None

    for _, satir in df.iterrows():
        durum = satir["status"]

        if onceki_durum == "OK" and durum == "LOST":
            olaylar.append({"frame": int(satir["frame"]), "time_s": float(satir["time_s"]),
                            "olay": "kayıp", "aciklama": "OK->LOST"})
        elif onceki_durum == "LOST" and durum == "OK":
            olaylar.append({"frame": int(satir["frame"]), "time_s": float(satir["time_s"]),
                            "olay": "yeniden görünme", "aciklama": "LOST->OK"})

        onceki_durum = durum

    return olaylar


def ozet_istatistik(df):
    """Takip tablosundan özet istatistikleri hesaplar.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu.

    Çıktı:
        dict:
            - "toplam_kare"       (int):   Tablodaki kare sayısı
            - "ok_kare"           (int):   Takibin başarılı olduğu kare sayısı
            - "lost_kare"         (int):   Hedefin kayıp olduğu kare sayısı
            - "lost_yuzdesi"      (float): lost_kare / toplam_kare * 100
            - "kayip_olay_sayisi" (int):   OK->LOST geçişlerinin sayısı
            - "ortalama_hiz"      (float): Ortalama hız (px/s)
            - "maks_hiz"          (float): En yüksek hız (px/s)
            - "toplam_yol_px"     (float): Toplam yol uzunluğu (piksel);
              ardışık OK karelerdeki merkez mesafelerinin toplamı

    Örnek:
        >>> ozet_istatistik(df)["lost_yuzdesi"]
        3.2
    """
    toplam_kare = len(df)
    lost_kare = int((df["status"] == "LOST").sum())
    ok_kare = toplam_kare - lost_kare

    # Hız sütunundaki boş hücreler (NaN) ortalama/maksimum hesabına girmez
    hizlar = pd.to_numeric(df["speed_px_s"], errors="coerce").dropna()

    # Toplam yol: ardışık OK kareler arasındaki merkez mesafelerinin toplamı
    toplam_yol = 0.0
    onceki = None
    for _, satir in df.iterrows():
        if satir["status"] == "OK":
            if onceki is not None:
                toplam_yol += math.hypot(satir["cx"] - onceki["cx"], satir["cy"] - onceki["cy"])
            onceki = satir
        else:
            onceki = None  # kayıp sonrası ilk OK karede mesafe eklenmez

    kayip_sayisi = sum(1 for olay in kayip_olaylari(df) if olay["aciklama"] == "OK->LOST")

    return {
        "toplam_kare": toplam_kare,
        "ok_kare": ok_kare,
        "lost_kare": lost_kare,
        "lost_yuzdesi": round(100 * lost_kare / toplam_kare, 2) if toplam_kare > 0 else 0.0,
        "kayip_olay_sayisi": kayip_sayisi,
        "ortalama_hiz": round(float(hizlar.mean()), 2) if len(hizlar) > 0 else 0.0,
        "maks_hiz": round(float(hizlar.max()), 2) if len(hizlar) > 0 else 0.0,
        "toplam_yol_px": round(toplam_yol, 2),
    }
