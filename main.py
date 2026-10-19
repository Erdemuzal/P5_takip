"""
main.py - Uygulamanın giriş noktası
===================================
Sorumlu: 4. kişi (GUI ve entegrasyon)

Amaç:
    Diğer modülleri (video_giris, tracker, analiz, rapor) birleştirerek
    videoda seçilen hedefi takip etmek, sonucu ekranda göstermek ve
    CSV / video olarak kaydetmek.

Çalıştırma:
    python main.py

Klavye kontrolleri (OpenCV penceresinde):
    r      -> ROI seç (hedefi yeniden seç, tracker yeniden başlatılır)
    space  -> durdur / devam
    q      -> çık (kayıtlar kaydedilir)
"""

# import cv2
# import video_giris
# import tracker
# import analiz
# import rapor


def main():
    """Takip akışını baştan sona çalıştırır."""
    # TODO (4. kişi): Aşağıdaki adımları sırayla uygula.

    # 1) VİDEO AÇ
    #    - Video yolunu belirle (örn. "videolar/yaya1.mp4"; ileride argüman/GUI).
    #    - video_giris.video_bilgisi_oku(...) ile fps, genişlik, yükseklik al.
    #    - cv2.VideoCapture ile videoyu aç, ilk kareyi oku.

    # 2) ROI SEÇ
    #    - bbox = video_giris.roi_sec(ilk_kare)

    # 3) TRACKER BAŞLAT
    #    - t = tracker.tracker_olustur("CSRT")   # veya "KCF"
    #    - tracker.tracker_baslat(t, ilk_kare, bbox)
    #    - Çıktı videosu için: yazici = rapor.video_yazici_olustur(...)
    #    - kayitlar = [], onceki_kayit = None

    # 4) HER KAREDE GÜNCELLE (döngü)
    #    - kare oku; video bittiyse döngüden çık.
    #    - basarili, bbox = tracker.tracker_guncelle(t, kare)

    # 5) KAYIT OLUŞTUR
    #    - kayit = analiz.kayit_olustur(frame, fps, bbox, onceki_kayit)
    #    - kayitlar.append(kayit); onceki_kayit = kayit

    # 6) EKRANA ÇİZ
    #    - OK ise bbox'ı ve merkez noktasını çiz, geçmiş rotayı çizgiyle göster.
    #    - LOST ise kareye kırmızı "LOST" yaz.
    #    - Kare no, süre, hız bilgisini yaz; cv2.imshow ile göster;
    #      yazici.write(kare) ile çıktı videosuna ekle.

    # 7) KLAVYE KONTROLLERİ
    #    - tus = cv2.waitKey(1) & 0xFF
    #    - "r": ROI'yi yeniden seç, tracker'ı yeniden oluşturup başlat.
    #    - " " (space): durdur / devam (duraklatılmışken kare okuma).
    #    - "q": döngüden çık.

    # 8) CSV / VİDEO KAYDET
    #    - rapor.csv_kaydet(kayitlar, "ciktilar/<video>_<tracker>.csv")
    #    - İsteğe bağlı: rota_grafigi, hiz_grafigi, analiz.kayip_olaylari
    #    - yazici.release(), cap.release(), cv2.destroyAllWindows()
    raise NotImplementedError


if __name__ == "__main__":
    main()
