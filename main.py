"""
main.py - Uygulamanın giriş noktası
===================================

Amaç:
    Uygulamayı başlatmak. İki çalışma biçimi vardır:

    1) Grafik arayüz (argüman verilmezse):
           python main.py

    2) Komut satırı modu (--video verilirse):
           python main.py --video videolar/S1_normal_01.mp4 --tracker CSRT
                          --roi 100,80,60,90 --cikti ciktilar [--kalman] [--gostermeden]
                          [--on-isleme gauss]

       --roi verilmezse hedef, açılan OpenCV penceresinde fareyle seçilir.
       Takip sırasında pencerede:  boşluk = durdur/devam,  q = çık.

Komut satırı modunun çıktıları (--cikti klasörüne):
    <video>_<TRACKER>.csv          takip tablosu (ortak format)
    <video>_<TRACKER>_olaylar.csv  kayıp / yeniden görünme / yeniden tespit olayları
    <video>_<TRACKER>_rota.png     rota grafiği
    <video>_<TRACKER>_hiz.png      hız grafiği
    <video>_<TRACKER>.mp4          üzerine çizim yapılmış video
"""

import argparse
import os
import sys

import cv2

import analiz
import on_isleme
import rapor
import video_giris
from takip_oturumu import videoyu_isle


def argumanlari_oku():
    """Komut satırı argümanlarını tanımlar ve okur."""
    ayristirici = argparse.ArgumentParser(
        description="P5 - Video Tabanlı Kişi/Nesne Takip Modülü. "
                    "Argüman verilmezse grafik arayüz açılır.")
    ayristirici.add_argument("--video", help="Takip edilecek video dosyası")
    ayristirici.add_argument("--tracker", default="CSRT", choices=["CSRT", "KCF"],
                             help="Kullanılacak tracker (varsayılan: CSRT)")
    ayristirici.add_argument("--roi", help="Başlangıç kutusu: x,y,w,h (verilmezse fareyle seçilir)")
    ayristirici.add_argument("--cikti", default="ciktilar", help="Çıktı klasörü (varsayılan: ciktilar)")
    ayristirici.add_argument("--kalman", action="store_true",
                             help="Kalman tahmini ve yeniden tespiti aç")
    ayristirici.add_argument("--on-isleme", default="yok", choices=list(on_isleme.FILTRELER),
                             help="Karelere uygulanacak ön işleme filtresi (varsayılan: yok)")
    ayristirici.add_argument("--gostermeden", action="store_true",
                             help="Takip penceresini açmadan çalış")
    return ayristirici.parse_args()


def roi_metnini_coz(metin):
    """ "x,y,w,h" biçimindeki metni (x, y, w, h) tam sayı demetine çevirir.

    Örnek:
        >>> roi_metnini_coz("100,80,60,90")
        (100, 80, 60, 90)
    """
    parcalar = metin.split(",")
    if len(parcalar) != 4:
        raise ValueError("--roi değeri x,y,w,h biçiminde olmalı, örn. 100,80,60,90")
    return tuple(int(parca) for parca in parcalar)


def ilk_kareyi_oku(video_yolu):
    """Videonun ilk karesini döndürür (ROI seçimi için)."""
    cap = cv2.VideoCapture(video_yolu)
    okundu, kare = cap.read()
    cap.release()
    if not okundu:
        raise IOError(f"Videodan kare okunamadı: {video_yolu}")
    return kare


def komut_satiri_modu(args):
    """Videoyu arayüz olmadan takip eder ve çıktıları kaydeder."""
    # 1) VİDEO BİLGİSİ
    bilgi = video_giris.video_bilgisi_oku(args.video)
    print(f"Video: {args.video}")
    print(f"  Çözünürlük: {bilgi['genislik']} x {bilgi['yukseklik']}, FPS: {bilgi['fps']:.2f}, "
          f"Süre: {bilgi['sure_s']:.2f} s, Kare sayısı: {bilgi['kare_sayisi']}")

    # 2) ROI: argümandan al veya fareyle seçtir
    if args.roi:
        bbox = roi_metnini_coz(args.roi)
    else:
        bbox = video_giris.roi_sec(ilk_kareyi_oku(args.video))
    if bbox[2] <= 0 or bbox[3] <= 0:
        print("ROI seçilmedi, çıkılıyor.")
        return

    # 3) ÇIKTI DOSYA ADLARI
    video_adi = os.path.splitext(os.path.basename(args.video))[0]
    on_ek = os.path.join(args.cikti, f"{video_adi}_{args.tracker}")
    if args.kalman:
        on_ek += "_kalman"
    if args.on_isleme != "yok":
        on_ek += "_" + args.on_isleme

    # 4) TAKİP (her karede: tracker güncelle -> kayıt oluştur -> çiz -> videoya yaz)
    oturum, ilk_kare = videoyu_isle(
        args.video, bbox, tracker_adi=args.tracker, kalman_acik=args.kalman,
        islenmis_video_yolu=on_ek + ".mp4", goster=not args.gostermeden,
        on_isleme_filtresi=args.on_isleme)

    # 5) ÇIKTILARI KAYDET
    tablo = oturum.tablo()
    rapor.csv_kaydet(oturum.kayitlar, on_ek + ".csv")
    rapor.olaylari_kaydet(oturum.tum_olaylar(), on_ek + "_olaylar.csv")
    rapor.rota_grafigi(tablo, on_ek + "_rota.png", ilk_kare)
    rapor.hiz_grafigi(tablo, on_ek + "_hiz.png")

    # 6) ÖZET
    ozet = analiz.ozet_istatistik(tablo)
    print(f"Takip tamamlandı ({args.tracker}{', Kalman açık' if args.kalman else ''}, "
          f"ön işleme: {args.on_isleme}).")
    print(f"  İşlenen kare: {ozet['toplam_kare']}  (OK: {ozet['ok_kare']}, LOST: {ozet['lost_kare']})")
    print(f"  Kayıp yüzdesi: %{ozet['lost_yuzdesi']}, kayıp olayı sayısı: {ozet['kayip_olay_sayisi']}")
    print(f"  Ortalama hız: {ozet['ortalama_hiz']} px/s, en yüksek hız: {ozet['maks_hiz']} px/s")
    print(f"  Toplam yol: {ozet['toplam_yol_px']} px, işlem hızı: {oturum.islem_fps():.1f} kare/s "
          f"(filtre: {oturum.filtre_ms_kare():.2f} ms/kare)")
    print(f"  {rapor.KALIBRASYON_NOTU}")
    print(f"Çıktılar: {on_ek}.csv, _olaylar.csv, _rota.png, _hiz.png, .mp4")


def main():
    """Argümanlara göre grafik arayüzü veya komut satırı modunu başlatır."""
    # Windows konsolunda Türkçe karakterlerin düzgün görünmesi için
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    args = argumanlari_oku()

    if args.video is None:
        # Argüman yok: grafik arayüzü aç
        from gui import TakipArayuzu
        TakipArayuzu().calistir()
    else:
        komut_satiri_modu(args)


if __name__ == "__main__":
    main()
