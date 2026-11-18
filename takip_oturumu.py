"""
takip_oturumu.py - Bir videonun takip oturumu
=============================================

Amaç:
    Tracker, analiz ve (isteğe bağlı) Kalman adımlarını tek bir yerde
    birleştirmek. Grafik arayüz (gui.py), komut satırı modu (main.py) ve
    deney betiği (deney_calistir.py) aynı sınıfı kullanır; böylece takip
    mantığı tek bir yerde durur.

Kullanım:
    oturum = TakipOturumu(fps=30.0, tracker_adi="CSRT", kalman_acik=False, on_isleme="yok")
    oturum.baslat(ilk_kare, bbox, frame_no=0)
    for her yeni kare:
        kayit = oturum.adim(kare, frame_no)
    oturum.kayitlar       -> CSV satırları
    oturum.tum_olaylar()  -> kayıp / yeniden görünme / yeniden tespit olayları

Ön işleme filtresi:
    Seçilen filtre (bkz. on_isleme.py) HER kareye aynı şekilde uygulanır:
    tracker'ın başlatıldığı ilk kareye, takip edilen her kareye ve Kalman
    yeniden tespitinde kullanılan şablona. Tracker yalnızca filtreli kareyi
    görür; ekrana çizim ve işlenmiş video ise ÖZGÜN kare üzerine yapılır.
    Filtreler geometriyi değiştirmediği için kutular iki karede de aynı yerdedir.
"""

import math
import time

import cv2

import pandas as pd

import analiz
import kalman_tahmin
import on_isleme
import rapor
import tracker
import video_giris


# Kayıptan sonra tracker'ın verdiği kutu, son geçerli kutudan bu katsayı x
# kutu boyutundan daha uzaktaysa "sahte" sayılır (bkz. _sicrama_var_mi).
SICRAMA_KATSAYISI = 2.0


class TakipOturumu:
    """Tek bir hedefin bir video boyunca takibini yürütür."""

    def __init__(self, fps, tracker_adi="CSRT", kalman_acik=False, on_isleme_filtresi="yok",
                 on_isleme_parametresi=None):
        """
        Girdi:
            fps (float): Videonun fps değeri (zaman ve hız hesabı için).
            tracker_adi (str): "CSRT" veya "KCF".
            kalman_acik (bool): True ise Kalman tahmini ve yeniden tespit kullanılır.
            on_isleme_filtresi (str): Karelere uygulanacak ön işleme filtresi
                (on_isleme.FILTRELER'den biri; varsayılan "yok").
            on_isleme_parametresi (float | None): Filtre parametresi (yalnızca
                parametre taraması için; bkz. on_isleme.on_isle). None = varsayılan.
        """
        if on_isleme_filtresi not in on_isleme.FILTRELER:
            raise ValueError(f"Bilinmeyen filtre: {on_isleme_filtresi}")

        self.fps = fps
        self.tracker_adi = tracker_adi
        self.kalman_acik = kalman_acik
        self.on_isleme_filtresi = on_isleme_filtresi
        self.on_isleme_parametresi = on_isleme_parametresi

        self.tracker = None
        self.kayitlar = []         # her kare için bir kayıt (CSV satırı)
        self.ek_olaylar = []       # "yeniden tespit" olayları
        self.islem_suresi = 0.0    # takip adımlarında geçen toplam süre, filtre dahil (saniye)
        self.filtre_suresi = 0.0   # bunun yalnızca ön işleme filtresine harcanan kısmı (saniye)
        self.son_gecerli_bbox = None   # hedefin en son görüldüğü kutu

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

        # Tracker, takip sırasında gördüğü kareyle aynı biçimde (filtreli)
        # başlatılmalıdır; yoksa öğrendiği görünüm ile aradığı görünüm farklı olur.
        islenmis = on_isleme.on_isle(kare, self.on_isleme_filtresi, self.on_isleme_parametresi)

        self.tracker = tracker.tracker_olustur(self.tracker_adi)
        tracker.tracker_baslat(self.tracker, islenmis, (x, y, w, h))

        if self.kalman_acik:
            self.kalman = kalman_tahmin.kalman_olustur(x + w / 2, y + h / 2)
            # Şablon yalnızca ilk başlatmada alınır (ilk karedeki hedef)
            if self.sablon is None:
                self.sablon = islenmis[y:y + h, x:x + w].copy()   # şablon da filtreli

        self.tahmin_merkezi = None
        self.kayip_kare_sayaci = 0
        self.son_gecerli_bbox = (x, y, w, h)

        return self._kayit_ekle(frame_no, (x, y, w, h))

    def adim(self, kare, frame_no):
        """Yeni bir kareyi işler ve o kareye ait kaydı döndürür.

        Girdi:
            kare (numpy.ndarray): Özgün BGR kare (bu fonksiyon onu değiştirmez).
            frame_no (int): Karenin videodaki numarası.

        Çıktı:
            dict: Ortak formatta kayıt (status "OK" veya "LOST").
        """
        baslangic = time.perf_counter()

        # 1) Ön işleme filtresi (süresi ayrıca ölçülür)
        islenmis = on_isleme.on_isle(kare, self.on_isleme_filtresi, self.on_isleme_parametresi)
        self.filtre_suresi += time.perf_counter() - baslangic

        # 2) Takip filtreli kare üzerinde yapılır
        basarili, bbox = tracker.tracker_guncelle(self.tracker, islenmis)

        # Kayıptan sonra gelen kutu tutarsızsa (uzağa sıçramışsa) kabul etme
        if basarili and self._sicrama_var_mi(bbox):
            basarili, bbox = False, None
        if basarili:
            self.son_gecerli_bbox = bbox

        if self.kalman_acik:
            self._kalman_adimi(islenmis, frame_no, basarili, bbox)

        self.islem_suresi += time.perf_counter() - baslangic

        # Kalman ile tahmin edilen karelerde bile bbox None kalır; yani CSV'ye
        # "LOST" yazılır. Tahmin bir ölçüm değildir (dürüst ölçüm ilkesi).
        return self._kayit_ekle(frame_no, bbox if basarili else None)

    def _sicrama_var_mi(self, bbox):
        """Kayıptan sonra gelen ilk kutunun inandırıcı olup olmadığını denetler.

        Neden gerekli: OpenCV'nin CSRT tracker'ı hedefi bir kez kaybedince
        arama merkezini görüntünün sol üst köşesine taşıyor ve sonraki
        karelerde orada sahte bir "bulundu" sonucu veriyor. Tracker'lar hedefi
        yalnızca son konumunun yakınında arayabildiği için, kayıptan sonra
        gelen kutu son geçerli kutudan çok uzaktaysa sahte kabul edilir.

        Çıktı:
            bool: True ise kutu reddedilmeli (kare "LOST" sayılır).
        """
        onceki = self.kayitlar[-1]
        if onceki["status"] == "OK":
            return False   # kesintisiz takipte denetim yapılmaz

        x, y, w, h = bbox
        sx, sy, sw, sh = self.son_gecerli_bbox
        mesafe = math.hypot((x + w / 2) - (sx + sw / 2), (y + h / 2) - (sy + sh / 2))
        return mesafe > SICRAMA_KATSAYISI * max(sw, sh)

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
        self.son_gecerli_bbox = bulunan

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

    def filtre_ms_kare(self):
        """Ön işleme filtresinin kare başına ortalama süresini (milisaniye) döndürür."""
        islenen = len(self.kayitlar) - 1
        if islenen <= 0:
            return 0.0
        return 1000 * self.filtre_suresi / islenen

    def islem_fps(self):
        """Saniyede işlenen kare sayısını döndürür (filtre + takip hızı)."""
        islenen = len(self.kayitlar) - 1   # ilk kare başlatma karesidir
        if self.islem_suresi <= 0 or islenen <= 0:
            return 0.0
        return islenen / self.islem_suresi


def videoyu_isle(video_yolu, bbox, tracker_adi="CSRT", kalman_acik=False,
                 baslangic_karesi=0, islenmis_video_yolu=None, goster=False,
                 on_isleme_filtresi="yok", on_isleme_parametresi=None):
    """Bir videoyu baştan sona takip eder (arayüz olmadan).

    Komut satırı modu ve deney betiği bu fonksiyonu kullanır.

    Girdi:
        video_yolu (str): Video dosyası.
        bbox (tuple): Başlangıç karesindeki hedef kutusu (x, y, w, h).
        tracker_adi (str): "CSRT" veya "KCF".
        kalman_acik (bool): Kalman tahmini / yeniden tespit kullanılsın mı?
        baslangic_karesi (int): Takibin başlayacağı kare (genellikle 0).
        islenmis_video_yolu (str | None): Verilirse üzerine çizim yapılmış
            video bu dosyaya kaydedilir.
        goster (bool): True ise takip bir OpenCV penceresinde canlı gösterilir
            (boşluk = durdur/devam, q = çık).
        on_isleme_filtresi (str): Ön işleme filtresi (varsayılan "yok").
            İşlenmiş video özgün kare üzerine çizilir; etkin filtrenin adı
            karenin üzerine yazılır.

    Çıktı:
        tuple: (oturum, ilk_kare)
            - oturum (TakipOturumu): kayitlar ve olaylar burada.
            - ilk_kare (numpy.ndarray): Takibin başladığı kare (rota grafiği için).

    Örnek:
        >>> oturum, ilk_kare = videoyu_isle("videolar/S1_normal_01.mp4", (100, 80, 60, 90))
        >>> len(oturum.kayitlar)
        240
    """
    bilgi = video_giris.video_bilgisi_oku(video_yolu)
    cap = cv2.VideoCapture(str(video_yolu))

    # Başlangıç karesine kadar olan kareleri atla
    for _ in range(baslangic_karesi):
        cap.read()

    okundu, kare = cap.read()
    if not okundu:
        cap.release()
        raise IOError(f"Videodan kare okunamadı: {video_yolu}")
    ilk_kare = kare.copy()

    oturum = TakipOturumu(bilgi["fps"], tracker_adi, kalman_acik, on_isleme_filtresi,
                          on_isleme_parametresi)
    kayit = oturum.baslat(kare, bbox, baslangic_karesi)

    yazici = None
    if islenmis_video_yolu is not None:
        yazici = rapor.video_yazici_olustur(islenmis_video_yolu, bilgi["fps"],
                                            bilgi["genislik"], bilgi["yukseklik"])

    rota = []            # çizim için merkez noktaları
    frame_no = baslangic_karesi
    cizim_gerekli = goster or yazici is not None

    while True:
        # Bu karenin çıktısını üret (çizim, video, ekran)
        if cizim_gerekli:
            rota.append((kayit["cx"], kayit["cy"]) if kayit["status"] == "OK" else None)
            rapor.kareye_ciz(kare, kayit, rota, bilgi["kare_sayisi"], oturum.tahmin_merkezi,
                             on_isleme_filtresi)
            if yazici is not None:
                yazici.write(kare)
            if goster and not _pencerede_goster(kare):
                break   # kullanıcı q tuşuna bastı

        # Sıradaki kareyi oku ve takip et
        okundu, kare = cap.read()
        if not okundu:
            break
        frame_no += 1
        kayit = oturum.adim(kare, frame_no)

    cap.release()
    if yazici is not None:
        yazici.release()
    if goster:
        cv2.destroyAllWindows()

    return oturum, ilk_kare


def _pencerede_goster(kare):
    """Kareyi OpenCV penceresinde gösterir; kullanıcı çıkmak isterse False döndürür.

    Tuşlar: boşluk = durdur/devam, q = çık.
    """
    cv2.imshow("Takip (bosluk: durdur/devam, q: cik)", kare)
    tus = cv2.waitKey(1) & 0xFF
    if tus == ord(" "):
        # Duraklatıldı: tekrar boşluğa veya q'ya basılana kadar bekle
        while True:
            tus = cv2.waitKey(50) & 0xFF
            if tus in (ord(" "), ord("q")):
                break
    return tus != ord("q")
