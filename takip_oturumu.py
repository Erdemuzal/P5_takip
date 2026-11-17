"""
takip_oturumu.py - Bir videonun takip oturumu
=============================================

Amaç:
    Tracker, analiz ve (isteğe bağlı) Kalman adımlarını tek bir yerde
    birleştirmek. Grafik arayüz (gui.py), komut satırı modu (main.py) ve
    deney betiği (deney_calistir.py) aynı sınıfı kullanır; böylece takip
    mantığı tek bir yerde durur.

Kullanım:
    oturum = TakipOturumu(fps=30.0, tracker_adi="CSRT", kalman_acik=False)
    oturum.baslat(ilk_kare, bbox, frame_no=0)
    for her yeni kare:
        kayit = oturum.adim(kare, frame_no)
    oturum.kayitlar       -> CSV satırları
    oturum.tum_olaylar()  -> kayıp / yeniden görünme / yeniden tespit olayları
"""

import time

import pandas as pd

import analiz
import kalman_tahmin
import tracker


class TakipOturumu:
    """Tek bir hedefin bir video boyunca takibini yürütür."""

    def __init__(self, fps, tracker_adi="CSRT", kalman_acik=False):
        """
        Girdi:
            fps (float): Videonun fps değeri (zaman ve hız hesabı için).
            tracker_adi (str): "CSRT" veya "KCF".
            kalman_acik (bool): True ise Kalman tahmini ve yeniden tespit kullanılır.
        """
        self.fps = fps
        self.tracker_adi = tracker_adi
        self.kalman_acik = kalman_acik

        self.tracker = None
        self.kayitlar = []         # her kare için bir kayıt (CSV satırı)
        self.ek_olaylar = []       # "yeniden tespit" olayları
        self.islem_suresi = 0.0    # takip adımlarında geçen toplam süre (saniye)

        # Kalman / yeniden tespit ile ilgili değişkenler
        self.kalman = None
        self.sablon = None           # ilk karedeki hedef görüntüsü
        self.tahmin_merkezi = None   # kayıp sırasında çizilecek tahmin (cx, cy) veya None
        self.arama_merkezi = None    # şablon aramasının yapılacağı merkez
        self.kayip_kare_sayaci = 0   # hedef kaç karedir kayıp

    def baslat(self, kare, bbox, frame_no=0):
        """Takibi verilen karede ve kutuda başlatır; ilk kaydı oluşturur.

        Girdi:
            kare (numpy.ndarray): BGR kare.
            bbox (tuple): (x, y, w, h) - seçilen ROI.
            frame_no (int): Bu karenin videodaki numarası.

        Çıktı:
            dict: Bu kareye ait kayıt (status = "OK").
        """
        x, y, w, h = [int(deger) for deger in bbox]

        self.tracker = tracker.tracker_olustur(self.tracker_adi)
        tracker.tracker_baslat(self.tracker, kare, (x, y, w, h))

        if self.kalman_acik:
            self.kalman = kalman_tahmin.kalman_olustur(x + w / 2, y + h / 2)
            # Şablon yalnızca ilk başlatmada alınır (ilk karedeki hedef)
            if self.sablon is None:
                self.sablon = kare[y:y + h, x:x + w].copy()

        self.tahmin_merkezi = None
        self.kayip_kare_sayaci = 0

        return self._kayit_ekle(frame_no, (x, y, w, h))

    def adim(self, kare, frame_no):
        """Yeni bir kareyi işler ve o kareye ait kaydı döndürür.

        Girdi:
            kare (numpy.ndarray): BGR kare.
            frame_no (int): Karenin videodaki numarası.

        Çıktı:
            dict: Ortak formatta kayıt (status "OK" veya "LOST").
        """
        baslangic = time.perf_counter()

        basarili, bbox = tracker.tracker_guncelle(self.tracker, kare)

        if self.kalman_acik:
            self._kalman_adimi(kare, frame_no, basarili, bbox)

        self.islem_suresi += time.perf_counter() - baslangic

        # Kalman ile tahmin edilen karelerde bile bbox None kalır; yani CSV'ye
        # "LOST" yazılır. Tahmin bir ölçüm değildir (dürüst ölçüm ilkesi).
        return self._kayit_ekle(frame_no, bbox if basarili else None)

    def _kalman_adimi(self, kare, frame_no, basarili, bbox):
        """Kalman filtresini günceller; hedef kayıpsa yeniden tespit dener."""
        tahmin = kalman_tahmin.kalman_tahmin(self.kalman)

        if basarili:
            # Tracker hedefi buldu: filtreyi gerçek ölçümle düzelt
            x, y, w, h = bbox
            kalman_tahmin.kalman_duzelt(self.kalman, x + w / 2, y + h / 2)
            self.tahmin_merkezi = None
            self.kayip_kare_sayaci = 0
            return

        # Tracker hedefi kaybetti
        self.kayip_kare_sayaci += 1

        # Kısa bir pencere boyunca tahmin güncellenir ve ekranda gösterilir.
        # Pencere bitince tahmin çizilmez; arama son tahminin çevresinde sürer.
        if self.kayip_kare_sayaci <= kalman_tahmin.TAHMIN_PENCERESI:
            self.tahmin_merkezi = tahmin
            self.arama_merkezi = tahmin
        else:
            self.tahmin_merkezi = None

        # Arama bölgesi, kayıp süresi uzadıkça büyür (hedef uzaklaşmış olabilir)
        sablon_h, sablon_w = self.sablon.shape[:2]
        yaricap = 1.5 * max(sablon_w, sablon_h) + 10 * self.kayip_kare_sayaci
        skor, bulunan = kalman_tahmin.sablonla_ara(kare, self.sablon, self.arama_merkezi, yaricap)

        if bulunan is None or skor < kalman_tahmin.ESLESME_ESIGI:
            return   # hedef bulunamadı, kayıp devam ediyor

        # Hedef şablon eşleşmesiyle bulundu: tracker'ı o konumda yeniden başlat.
        # Bu kare CSV'de yine "LOST" kalır; takip bir sonraki kareden devam eder.
        self.tracker = tracker.tracker_olustur(self.tracker_adi)
        tracker.tracker_baslat(self.tracker, kare, bulunan)
        x, y, w, h = bulunan
        self.kalman = kalman_tahmin.kalman_olustur(x + w / 2, y + h / 2)
        self.ek_olaylar.append({
            "frame": frame_no,
            "time_s": round(frame_no / self.fps, 4),
            "olay": "yeniden tespit",
            "aciklama": f"şablon skoru {skor:.2f}",
        })
        self.tahmin_merkezi = None
        self.kayip_kare_sayaci = 0

    def _kayit_ekle(self, frame_no, bbox):
        """Kare için kayıt oluşturur, listeye ekler ve döndürür."""
        onceki = self.kayitlar[-1] if self.kayitlar else None
        kayit = analiz.kayit_olustur(frame_no, self.fps, bbox, onceki)
        self.kayitlar.append(kayit)
        return kayit

    def tablo(self):
        """Kayıtları pandas tablosu (DataFrame) olarak döndürür."""
        return pd.DataFrame(self.kayitlar, columns=analiz.SUTUNLAR)

    def tum_olaylar(self):
        """Kayıp, yeniden görünme ve yeniden tespit olaylarını kare sırasıyla döndürür."""
        olaylar = analiz.kayip_olaylari(self.tablo()) + self.ek_olaylar
        return sorted(olaylar, key=lambda olay: olay["frame"])

    def islem_fps(self):
        """Saniyede işlenen kare sayısını döndürür (takip hızı)."""
        islenen = len(self.kayitlar) - 1   # ilk kare başlatma karesidir
        if self.islem_suresi <= 0 or islenen <= 0:
            return 0.0
        return islenen / self.islem_suresi
