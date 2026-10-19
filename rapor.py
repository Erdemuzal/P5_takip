"""
rapor.py - Raporlama ve çıktı kaydetme
======================================
Sorumlu: 6. kişi (raporlama, rapor ve sunum)

Amaç:
    Takip kayıtlarını CSV'ye yazmak, rota ve hız grafiklerini çizmek ve
    işaretlenmiş (bbox çizilmiş) çıktı videosunu kaydetmek için yardımcı
    fonksiyonlar sağlamak. Tüm çıktılar ciktilar/ klasörüne yazılır.

Bağımlılıklar: pandas, matplotlib, cv2
"""


def csv_kaydet(kayitlar, yol):
    """Kayıt listesini ortak formatta CSV dosyasına yazar.

    Girdi:
        kayitlar (list[dict]): analiz.kayit_olustur() çıktılarının listesi.
        yol (str): Kaydedilecek dosya yolu, örn. "ciktilar/yaya1_csrt.csv".

    Çıktı:
        None (dosya diske yazılır). Sütun sırası analiz.SUTUNLAR olmalı;
        None değerler boş hücre olarak yazılmalı.

    Örnek:
        >>> csv_kaydet(kayitlar, "ciktilar/yaya1_csrt.csv")
    """
    # TODO (6. kişi): pandas.DataFrame(kayitlar, columns=SUTUNLAR).to_csv(yol, index=False)
    raise NotImplementedError


def rota_grafigi(df, yol):
    """Hedefin merkez noktalarından (cx, cy) rota grafiği çizip kaydeder.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu.
        yol (str): PNG dosya yolu, örn. "ciktilar/yaya1_rota.png".

    Çıktı:
        None (grafik dosyaya kaydedilir).
        Not: Görüntü koordinatlarında y aşağı doğru artar; y ekseni ters
        çevrilmeli (ax.invert_yaxis()).

    Örnek:
        >>> rota_grafigi(df, "ciktilar/yaya1_rota.png")
    """
    # TODO (6. kişi): matplotlib ile cx-cy çiz, başlangıç/bitiş işaretle, savefig.
    raise NotImplementedError


def hiz_grafigi(df, yol):
    """Zamana göre piksel hızını (speed_px_s - time_s) çizip kaydeder.

    Girdi:
        df (pandas.DataFrame): Ortak formatta takip tablosu.
        yol (str): PNG dosya yolu, örn. "ciktilar/yaya1_hiz.png".

    Çıktı:
        None (grafik dosyaya kaydedilir). LOST aralıkları boşluk olarak
        görünmeli (isteğe bağlı: gölgelendirilebilir).

    Örnek:
        >>> hiz_grafigi(df, "ciktilar/yaya1_hiz.png")
    """
    # TODO (6. kişi): time_s - speed_px_s çizgi grafiği, eksen etiketleri, savefig.
    raise NotImplementedError


def video_yazici_olustur(yol, fps, genislik, yukseklik):
    """İşaretlenmiş kareleri kaydetmek için bir cv2.VideoWriter oluşturur.

    Girdi:
        yol (str): Çıktı video yolu, örn. "ciktilar/yaya1_csrt.mp4".
        fps (float): Çıktı videonun fps değeri (giriş videosuyla aynı).
        genislik (int): Kare genişliği (piksel).
        yukseklik (int): Kare yüksekliği (piksel).

    Çıktı:
        cv2.VideoWriter: Açılmış yazıcı nesnesi. Kullanım sonunda
        yazici.release() çağrılmalı.

    Örnek:
        >>> yazici = video_yazici_olustur("ciktilar/out.mp4", 30.0, 1280, 720)
        >>> yazici.write(kare)
        >>> yazici.release()
    """
    # TODO (6. kişi): fourcc = cv2.VideoWriter_fourcc(*"mp4v"); cv2.VideoWriter(...)
    raise NotImplementedError
