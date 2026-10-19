"""
analiz.py - Rota, hız ve track-loss analizi
===========================================
Sorumlu: 3. kişi (rota / hız / track-loss)

Amaç:
    Her kare için tracker sonucundan ortak formattaki CSV satırını üretmek,
    piksel tabanlı hızı hesaplamak ve hedefin kaybolduğu / tekrar bulunduğu
    anları (track-loss olayları) tespit etmek.

ORTAK VERİ FORMATI (herkes bunu kullanacak)
-------------------------------------------
CSV, her satır bir kare. Sütunlar:

    frame,time_s,x,y,w,h,cx,cy,speed_px_s,status

- time_s     = frame / fps
- x, y       = bbox sol üst köşe;  cx = x + w/2,  cy = y + h/2
- speed_px_s = ardışık iki OK karedeki merkez mesafesi / süre
               (ilk karede ve LOST sonrası ilk karede boş)
- status     = "OK" veya "LOST"; LOST satırlarında sayısal sütunlar boş
               (frame ve time_s her zaman dolu)

Ground-truth dosyaları (ground_truth/ klasörü):

    frame,x,y,w,h
"""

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
    # TODO (3. kişi): time_s, cx, cy hesapla; önceki kayıt OK ise
    #                 merkezler arası Öklid mesafesi / (frame farkı / fps).
    raise NotImplementedError


def kayip_olaylari(df):
    """Takip tablosundaki OK->LOST ve LOST->OK geçişlerini bulur.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu (status sütunu var).

    Çıktı:
        list[dict]: Her geçiş için bir sözlük, örn.
            {"frame": 120, "time_s": 4.0, "olay": "OK->LOST"}

    Örnek:
        >>> kayip_olaylari(df)
        [{'frame': 120, 'time_s': 4.0, 'olay': 'OK->LOST'},
         {'frame': 150, 'time_s': 5.0, 'olay': 'LOST->OK'}]
    """
    # TODO (3. kişi): status sütununu bir önceki satırla karşılaştır,
    #                 değişen satırları listele.
    raise NotImplementedError
