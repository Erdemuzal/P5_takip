"""
sunum_videolari.py - Sunuma gömülecek iki demo videosunu üretir
===============================================================

Kendi çekimlerimizden, sistemin komut satırı moduyla (main.py --gostermeden)
üretilen işlenmiş videolar kullanılır; bunlar yalnızca görselleştirmedir,
deney sonuçlarını (ciktilar/deney/) değiştirmez.

    a) S4_cikis_06, CSRT                     -> s4_cikis_06_csrt.mp4
    b) S4_cikis_07, CSRT (sol) ve KCF (sağ)  -> s4_cikis_07_csrt_kcf.mp4
       aynı kareler, senkron; her panelin üstünde etiket.

PowerPoint uyumu için ffmpeg ile H.264 (yuv420p), 30 fps, sessiz .mp4'e
kodlanır. Çıktılar ciktilar/sunum_videolari/ altına yazılır (GitHub'a
yüklenmez). Ayrıca slaytta oynatmadan önce görünen "poster" kareleri PNG
olarak kaydedilir.

Kullanım (sunum_olustur.py otomatik çağırır):
    python sunum_videolari.py            # eksik olanları üretir
    python sunum_videolari.py --yenile   # hepsini yeniden üretir
"""

import argparse
import glob
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np
import pandas as pd

KLASOR = os.path.join("ciktilar", "sunum_videolari")
HAM_KLASOR = os.path.join(KLASOR, "ham")
VIDEO_06 = os.path.join(KLASOR, "s4_cikis_06_csrt.mp4")
VIDEO_07 = os.path.join(KLASOR, "s4_cikis_07_csrt_kcf.mp4")
POSTER_06 = os.path.join(KLASOR, "s4_cikis_06_csrt_poster.png")
POSTER_07 = os.path.join(KLASOR, "s4_cikis_07_csrt_kcf_poster.png")
FPS = 30
CRF_06 = 23        # H.264 kalite (düşük = daha kaliteli, daha büyük)
CRF_07 = 27        # ağaç dokusu + el sarsıntısı bit hızını artırır; birkaç MB için biraz yüksek
ETIKET_YUKSEKLIGI = 56


def ffmpeg_bul():
    """ffmpeg.exe yolunu bulur: PATH, kayıt defterindeki PATH, WinGet klasörleri."""
    yol = shutil.which("ffmpeg")
    if yol:
        return yol
    if sys.platform == "win32":
        import winreg
        dizinler = []
        for kok, anahtar in ((winreg.HKEY_LOCAL_MACHINE,
                              r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                             (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(kok, anahtar) as k:
                    dizinler += os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]).split(";")
            except OSError:
                pass
        yerel = os.environ.get("LOCALAPPDATA", "")
        dizinler.append(os.path.join(yerel, "Microsoft", "WinGet", "Links"))
        dizinler += glob.glob(os.path.join(yerel, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "*", "bin"))
        for dizin in dizinler:
            aday = os.path.join(dizin.strip(), "ffmpeg.exe")
            if dizin.strip() and os.path.exists(aday):
                return aday
    sys.exit("ffmpeg bulunamadı. Kurulu olduğundan emin olun (ffmpeg -version).")


def ilk_gt_kutusu(video):
    """GT'deki ilk dolu kutuyu "x,y,w,h" metni olarak döndürür (deneylerdeki başlangıç)."""
    gt = pd.read_csv(os.path.join("ground_truth", f"{video}_gt.csv")).dropna()
    satir = gt.iloc[0]
    return ",".join(str(int(satir[a])) for a in ("x", "y", "w", "h"))


def cli_ile_isle(video, tracker):
    """main.py komut satırı moduyla işlenmiş videoyu üretir (pencere açmadan)."""
    os.makedirs(HAM_KLASOR, exist_ok=True)
    cikti = os.path.join(HAM_KLASOR, f"{video}_{tracker}.mp4")
    komut = [sys.executable, "main.py", "--video", os.path.join("videolar", f"{video}.mp4"),
             "--tracker", tracker, "--roi", ilk_gt_kutusu(video), "--cikti", HAM_KLASOR,
             "--gostermeden"]
    print("  " + " ".join(komut[1:]))
    subprocess.run(komut, check=True, stdout=subprocess.DEVNULL)
    return cikti


def kareleri_oku(yol):
    """Videonun tüm karelerini liste olarak okur."""
    kap = cv2.VideoCapture(yol)
    kareler = []
    while True:
        tamam, kare = kap.read()
        if not tamam:
            break
        kareler.append(kare)
    kap.release()
    return kareler


def etiket_bandi(genislik, metin):
    """Panelin üstüne konacak lacivert zeminli, beyaz yazılı etiket bandı."""
    bant = np.zeros((ETIKET_YUKSEKLIGI, genislik, 3), np.uint8)
    bant[:] = (0x63, 0x3B, 0x1F)  # BGR: #1F3B63
    yazi_tipi, olcek, kalinlik = cv2.FONT_HERSHEY_DUPLEX, 1.3, 2
    (g, y), _ = cv2.getTextSize(metin, yazi_tipi, olcek, kalinlik)
    cv2.putText(bant, metin, ((genislik - g) // 2, (ETIKET_YUKSEKLIGI + y) // 2), yazi_tipi, olcek,
                (255, 255, 255), kalinlik, cv2.LINE_AA)
    return bant


def yan_yana_birlestir(sol_yol, sag_yol, hedef):
    """İki işlenmiş videoyu aynı kare numaralarıyla yan yana birleştirir (ara dosya)."""
    sol, sag = kareleri_oku(sol_yol), kareleri_oku(sag_yol)
    if len(sol) != len(sag):
        sys.exit(f"Kare sayıları farklı: {len(sol)} / {len(sag)}")
    y, g = sol[0].shape[:2]
    ayirici = np.full((y + ETIKET_YUKSEKLIGI, 8, 3), 255, np.uint8)
    ust_sol, ust_sag = etiket_bandi(g, "CSRT"), etiket_bandi(g, "KCF")
    yazici = cv2.VideoWriter(hedef, cv2.VideoWriter_fourcc(*"mp4v"), FPS,
                             (2 * g + ayirici.shape[1], y + ETIKET_YUKSEKLIGI))
    for a, b in zip(sol, sag):
        yazici.write(np.hstack([np.vstack([ust_sol, a]), ayirici, np.vstack([ust_sag, b])]))
    yazici.release()


def h264_kodla(ffmpeg, kaynak, hedef, crf, en_fazla_genislik=1920):
    """PowerPoint uyumlu H.264 / yuv420p / 30 fps / sessiz mp4 üretir."""
    olcek = f"scale='min({en_fazla_genislik},iw)':-2:flags=lanczos"
    komut = [ffmpeg, "-y", "-loglevel", "error", "-i", kaynak, "-vf", olcek, "-r", str(FPS),
             "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-profile:v", "high",
             "-level", "4.1", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", hedef]
    subprocess.run(komut, check=True)


def poster_kaydet(video_yolu, kare_no, hedef):
    """Kodlanmış videodan verilen kareyi PNG olarak kaydeder."""
    kap = cv2.VideoCapture(video_yolu)
    kap.set(cv2.CAP_PROP_POS_FRAMES, kare_no)
    tamam, kare = kap.read()
    kap.release()
    if not tamam:
        sys.exit(f"Poster karesi okunamadı: {video_yolu} kare {kare_no}")
    cv2.imwrite(hedef, kare)


def poster_karesi_07():
    """S4_cikis_07'de hedefin kadraj dışında olduğu ilk GT karesinden 1 s sonrası."""
    gt = pd.read_csv(os.path.join("ground_truth", "S4_cikis_07_gt.csv"))
    return int(gt[gt["x"].isna()]["frame"].min()) + FPS


def videolari_hazirla(yenile=False):
    """İki sunum videosunu ve poster karelerini (yoksa veya yenile=True ise) üretir."""
    hedefler = [VIDEO_06, VIDEO_07, POSTER_06, POSTER_07]
    if not yenile and all(os.path.exists(h) for h in hedefler):
        return
    ffmpeg = ffmpeg_bul()
    os.makedirs(KLASOR, exist_ok=True)
    print("Sunum videoları üretiliyor (komut satırı modu, pencere açılmaz):")
    ham_06 = cli_ile_isle("S4_cikis_06", "CSRT")
    ham_07_csrt = cli_ile_isle("S4_cikis_07", "CSRT")
    ham_07_kcf = cli_ile_isle("S4_cikis_07", "KCF")
    ara_07 = os.path.join(HAM_KLASOR, "S4_cikis_07_yan_yana.mp4")
    yan_yana_birlestir(ham_07_csrt, ham_07_kcf, ara_07)
    h264_kodla(ffmpeg, ham_06, VIDEO_06, CRF_06)
    h264_kodla(ffmpeg, ara_07, VIDEO_07, CRF_07)
    poster_kaydet(VIDEO_06, 0, POSTER_06)
    poster_kaydet(VIDEO_07, poster_karesi_07(), POSTER_07)
    for yol in (VIDEO_06, VIDEO_07):
        print(f"  {yol}: {os.path.getsize(yol) / 1e6:.1f} MB")


# ---------------------------------------------------------------------------
# OTB örnek videoları: senaryo başına bir video, solda CSRT, sağda KCF + GT kutusu
# ---------------------------------------------------------------------------

# (video, senaryo etiketi, OTB dizisi) — eşleşme veri_seti/liste.csv ile denetlenir
OTB_VIDEOLARI = [("S1_normal_03", "S1 Normal", "Dancer2"),
                 ("S2_hizli_03", "S2 Hızlı", "Jumping"),
                 ("S3_kapanma_03", "S3 Kapanma", "Jogging"),
                 ("S4_cikis_03", "S4 Kadraj dışı", "Suv"),
                 ("S5_kamera_03", "S5 Kamera/ışık", "CarDark")]
OTB_OLCEK = 2            # küçük OTB karelerini büyütüp etiketleri keskin çizmek için
OTB_EN_UZUN_S = 20       # bundan uzun videolardan 15 s'lik bölüm alınır
OTB_KLIP_S = 15
CRF_OTB = 26        # büyütülmüş OTB kareleri; dokulu sahnelerde bit hızı yüksek


def otb_video_yolu(video):
    return os.path.join(KLASOR, f"{video.lower()}_csrt_kcf.mp4")


def otb_poster_yolu(video):
    return os.path.join(KLASOR, f"{video.lower()}_csrt_kcf_poster.png")


def otb_eslesmeyi_denetle():
    """OTB_VIDEOLARI'ndaki dizi adlarının veri_seti/liste.csv ile uyuştuğunu denetler."""
    liste = pd.read_csv(os.path.join("veri_seti", "liste.csv")).set_index("video")
    for video, _, dizi in OTB_VIDEOLARI:
        kaynak = liste.loc[f"{video}.mp4", "kaynak"]
        if f"({dizi}:" not in kaynak and f"({dizi})" not in kaynak:
            sys.exit(f"Eşleşme hatası: {video} -> {kaynak} (beklenen {dizi})")


def otb_klip_bilgisi(video):
    """Klip aralığı ve poster karesi (takip CSV'lerinden, deterministik).

    - Video OTB_EN_UZUN_S saniyeden kısaysa tamamı alınır; uzunsa iki izleyicinin
      durumunun ilk ayrıldığı kareden 1 s önce başlayan OTB_KLIP_S saniyelik bölüm.
    - Poster: KCF'nin LOST, CSRT'nin OK olduğu ilk kareden 1 s sonrası (klip içinde).
    Dönüş: dict(baslangic, bitis, poster, csrt, kcf) — csrt/kcf takip tabloları.
    """
    csrt = pd.read_csv(os.path.join(HAM_KLASOR, f"{video}_CSRT.csv"))
    kcf = pd.read_csv(os.path.join(HAM_KLASOR, f"{video}_KCF.csv"))
    toplam = len(csrt)
    farkli = csrt["frame"][(csrt["status"] != kcf["status"]).values]
    if toplam <= OTB_EN_UZUN_S * FPS:
        baslangic, bitis = 0, toplam - 1
    else:
        baslangic = max(0, int(farkli.min()) - FPS)
        bitis = min(toplam - 1, baslangic + OTB_KLIP_S * FPS - 1)
    ayrilma = csrt["frame"][((kcf["status"] == "LOST") & (csrt["status"] == "OK")).values]
    ayrilma = ayrilma[(ayrilma >= baslangic) & (ayrilma <= bitis)]
    poster = min(bitis, int(ayrilma.min()) + FPS) if len(ayrilma) else baslangic
    return {"baslangic": baslangic, "bitis": bitis, "poster": poster, "csrt": csrt, "kcf": kcf}


def otb_yan_yana(video, sol_yol, sag_yol, baslangic, bitis, hedef):
    """CSRT | KCF panellerini GT kutusuyla birleştirir (2 kat büyütülmüş, etiketli)."""
    gt = pd.read_csv(os.path.join("ground_truth", f"{video}_gt.csv")).set_index("frame")
    sol, sag = kareleri_oku(sol_yol), kareleri_oku(sag_yol)
    y0, g0 = sol[0].shape[:2]
    g, y = g0 * OTB_OLCEK, y0 * OTB_OLCEK
    ayirici = np.full((y + ETIKET_YUKSEKLIGI, 8, 3), 255, np.uint8)
    bantlar = []
    for ad in ("CSRT", "KCF"):
        bant = etiket_bandi(g, ad)
        cv2.putText(bant, "GT: ince beyaz kutu", (g - 250, ETIKET_YUKSEKLIGI - 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        bantlar.append(bant)
    yazici = cv2.VideoWriter(hedef, cv2.VideoWriter_fourcc(*"mp4v"), FPS,
                             (2 * g + ayirici.shape[1], y + ETIKET_YUKSEKLIGI))
    for kare_no in range(baslangic, bitis + 1):
        paneller = []
        for kare, bant in ((sol[kare_no], bantlar[0]), (sag[kare_no], bantlar[1])):
            buyuk = cv2.resize(kare, (g, y), interpolation=cv2.INTER_CUBIC)
            if kare_no in gt.index and not pd.isna(gt.loc[kare_no, "x"]):
                k = gt.loc[kare_no]
                x1, y1 = int(k.x * OTB_OLCEK), int(k.y * OTB_OLCEK)
                cv2.rectangle(buyuk, (x1, y1), (x1 + int(k.w * OTB_OLCEK), y1 + int(k.h * OTB_OLCEK)),
                              (255, 255, 255), 1, cv2.LINE_AA)
            paneller.append(np.vstack([bant, buyuk]))
        yazici.write(np.hstack([paneller[0], ayirici, paneller[1]]))
    yazici.release()


def otb_videolarini_hazirla(yenile=False):
    """Beş OTB örnek videosunu (yoksa veya yenile=True ise) üretir."""
    otb_eslesmeyi_denetle()
    eksik = [v for v, _, _ in OTB_VIDEOLARI
             if yenile or not (os.path.exists(otb_video_yolu(v)) and os.path.exists(otb_poster_yolu(v)))]
    if not eksik:
        return
    ffmpeg = ffmpeg_bul()
    os.makedirs(KLASOR, exist_ok=True)
    print("OTB örnek videoları üretiliyor (komut satırı modu, pencere açılmaz):")
    for video in eksik:
        sol = cli_ile_isle(video, "CSRT")
        sag = cli_ile_isle(video, "KCF")
        bilgi = otb_klip_bilgisi(video)
        ara = os.path.join(HAM_KLASOR, f"{video}_yan_yana.mp4")
        otb_yan_yana(video, sol, sag, bilgi["baslangic"], bilgi["bitis"], ara)
        h264_kodla(ffmpeg, ara, otb_video_yolu(video), CRF_OTB)
        poster_kaydet(otb_video_yolu(video), bilgi["poster"] - bilgi["baslangic"], otb_poster_yolu(video))
        print(f"  {otb_video_yolu(video)}: kare {bilgi['baslangic']}-{bilgi['bitis']}, "
              f"{os.path.getsize(otb_video_yolu(video)) / 1e6:.1f} MB")


def video_bilgisi(yol):
    """(süre_s, genişlik, yükseklik, boyut_MB) döndürür."""
    kap = cv2.VideoCapture(yol)
    kare = kap.get(cv2.CAP_PROP_FRAME_COUNT)
    fps = kap.get(cv2.CAP_PROP_FPS) or FPS
    g, y = int(kap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(kap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    kap.release()
    return kare / fps, g, y, os.path.getsize(yol) / 1e6


if __name__ == "__main__":
    ayristirici = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ayristirici.add_argument("--yenile", action="store_true", help="Var olan videoları da yeniden üret")
    yenile = ayristirici.parse_args().yenile
    videolari_hazirla(yenile)
    otb_videolarini_hazirla(yenile)
    for yol in [VIDEO_06, VIDEO_07] + [otb_video_yolu(v) for v, _, _ in OTB_VIDEOLARI]:
        sure, g, y, mb = video_bilgisi(yol)
        print(f"{yol}: {sure:.1f} s, {g}x{y}, {mb:.1f} MB")
