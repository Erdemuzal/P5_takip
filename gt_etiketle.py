"""
gt_etiketle.py - Kendi videolarınız için ground-truth etiketleme aracı
======================================================================

Amaç:
    Telefonla çekilen videolarda hedefin konumunu elle işaretleyip
    ground_truth/<video>_gt.csv dosyasını oluşturmak. Her N karede bir
    (varsayılan 10) kare gösterilir ve hedefin çevresine fareyle kutu çizilir.

Kullanım:
    python gt_etiketle.py videolar/S1_normal_06.mp4
    python gt_etiketle.py videolar/S1_normal_06.mp4 --adim 5
    python gt_etiketle.py videolar/S4_cikis_07.mp4 --kare 210 550   (yeniden etiketleme)

Tuşlar:
    Fare ile sürükle : hedefin çevresine kutu çiz (yeniden çizilebilir)
    ENTER / BOŞLUK   : kutuyu onayla ve sonraki kareye geç
    b                : hedef bu karede görünmüyor (boş satır yaz) ve geç
    g                : geri al (son etiketi sil ve o kareye dön)
    q / ESC          : kaydet ve çık

Kaldığı yerden devam:
    Etiketler her adımda dosyaya kaydedilir. Araç yeniden çalıştırıldığında
    daha önce etiketlenmiş kareler atlanır ve ilk etiketsiz kareden devam edilir.

Belirli kareleri yeniden etiketleme (--kare):
    Yalnızca verilen kareler açılır (GT dosyasında bulunmaları gerekir).
    Mevcut kutu sarı renkle (veya "boş" yazısıyla) gösterilir.
        Fare ile sürükle : yeni kutu çiz
        ENTER / BOŞLUK   : yeni kutuyu onayla
        b                : hedef görünmüyor (boş)
        s                : mevcut etiketi koru (değiştirme)
        q / ESC          : kalan kareleri atla; o ana kadarki kararları kaydet
    Dosyaya yazmadan önce yedek alınır (ground_truth/yedekler/). Yalnızca
    değişen satırlar yeniden yazılır; diğer satırlar ve satır sırası metin
    olarak birebir korunur.

Çıktı biçimi (GT CSV):
    frame,x,y,w,h      (hedef görünmüyorsa x,y,w,h boş)
"""

import argparse
import csv
import os
import shutil
import sys
import time

import cv2

import rapor
import veri_seti_listesi

PENCERE = "GT Etiketleme"
YEDEK_KLASORU = os.path.join("ground_truth", "yedekler")

# Büyük videolar ekrana sığsın diye gösterim en fazla bu boyuta küçültülür
EN_FAZLA_GENISLIK = 1280
EN_FAZLA_YUKSEKLIK = 720


def etiketleri_oku(gt_yolu):
    """Var olan GT dosyasını {frame: kutu veya None} sözlüğü olarak okur.

    Dosya yoksa boş sözlük döner. Boş satırlar (hedef görünmüyor) None olur.
    """
    etiketler = {}
    if not os.path.exists(gt_yolu):
        return etiketler

    with open(gt_yolu, newline="", encoding="utf-8") as dosya:
        for satir in csv.DictReader(dosya):
            frame_no = int(satir["frame"])
            if satir["x"] == "":
                etiketler[frame_no] = None
            else:
                etiketler[frame_no] = (int(float(satir["x"])), int(float(satir["y"])),
                                       int(float(satir["w"])), int(float(satir["h"])))
    return etiketler


def etiketleri_kaydet(gt_yolu, etiketler):
    """Etiket sözlüğünü kare sırasıyla GT dosyasına yazar."""
    klasor = os.path.dirname(gt_yolu)
    if klasor:
        os.makedirs(klasor, exist_ok=True)

    with open(gt_yolu, "w", newline="", encoding="utf-8") as dosya:
        yazici = csv.writer(dosya)
        yazici.writerow(["frame", "x", "y", "w", "h"])
        for frame_no in sorted(etiketler):
            kutu = etiketler[frame_no]
            if kutu is None:
                yazici.writerow([frame_no, "", "", "", ""])
            else:
                yazici.writerow([frame_no, *kutu])


def siradaki_kare(etiketlenecekler, etiketler):
    """Henüz etiketlenmemiş ilk karenin listedeki sırasını döndürür.

    Hepsi etiketlenmişse listenin uzunluğunu döndürür.
    """
    for sira, frame_no in enumerate(etiketlenecekler):
        if frame_no not in etiketler:
            return sira
    return len(etiketlenecekler)


def gosterim_olcegi(genislik, yukseklik):
    """Karenin ekrana sığması için gereken küçültme oranını döndürür (en fazla 1)."""
    return min(1.0, EN_FAZLA_GENISLIK / genislik, EN_FAZLA_YUKSEKLIK / yukseklik)


def kareyi_etiketle(kare, frame_no, toplam_kare, tamamlanan, toplam_etiket,
                    yeniden=False, mevcut=None):
    """Bir kareyi gösterir ve kullanıcının kararını bekler.

    Girdi:
        yeniden (bool): True ise yeniden etiketleme modudur: mevcut etiket
            gösterilir, "s" tuşu mevcut etiketi korur, "g" (geri al) yoktur.
        mevcut (tuple | None): Yeniden etiketlemede karenin mevcut kutusu
            (None = boş).

    Çıktı:
        tuple: (karar, kutu)
            karar: "kutu" (onaylandı), "bos" (hedef görünmüyor),
                   "geri" (geri al), "koru" (mevcut etiketi koru; yalnızca
                   yeniden modda) veya "cik" (kaydet ve çık)
            kutu : karar "kutu" ise (x, y, w, h) - videonun gerçek piksel
                   koordinatlarında; diğer durumlarda None
    """
    yukseklik, genislik = kare.shape[:2]
    olcek = gosterim_olcegi(genislik, yukseklik)
    kucuk = cv2.resize(kare, (int(genislik * olcek), int(yukseklik * olcek)))

    # Yeniden etiketlemede mevcut kutu sarı çizilir (gösterim ölçeğinde)
    if yeniden and mevcut is not None:
        mx, my, mw, mh = mevcut
        cv2.rectangle(kucuk, (int(mx * olcek), int(my * olcek)),
                      (int((mx + mw) * olcek), int((my + mh) * olcek)), rapor.SARI, 1)

    # Fare durumu: sürükleme başlangıcı ve çizilen kutu (gösterim koordinatında)
    fare = {"baslangic": None, "kutu": None}

    def fare_olayi(olay, x, y, bayraklar, ek):
        if olay == cv2.EVENT_LBUTTONDOWN:
            fare["baslangic"] = (x, y)
            fare["kutu"] = None
        elif olay == cv2.EVENT_MOUSEMOVE and fare["baslangic"] is not None:
            fare["kutu"] = (fare["baslangic"][0], fare["baslangic"][1], x, y)
        elif olay == cv2.EVENT_LBUTTONUP and fare["baslangic"] is not None:
            fare["kutu"] = (fare["baslangic"][0], fare["baslangic"][1], x, y)
            fare["baslangic"] = None

    cv2.namedWindow(PENCERE)
    cv2.setMouseCallback(PENCERE, fare_olayi)

    while True:
        gosterim = kucuk.copy()
        if fare["kutu"] is not None:
            x0, y0, x1, y1 = fare["kutu"]
            cv2.rectangle(gosterim, (x0, y0), (x1, y1), rapor.YESIL, 2)

        if yeniden:
            mevcut_metni = "boş" if mevcut is None else ",".join(str(d) for d in mevcut)
            satirlar = [
                (f"Kare {frame_no}   (düzeltme {tamamlanan + 1} / {toplam_etiket})   "
                 f"Mevcut: {mevcut_metni}", (255, 255, 255)),
                ("Fare: yeni kutu | ENTER/BOŞLUK: onayla | b: boş | s: mevcut kalsın | q: çık",
                 rapor.SARI),
            ]
        else:
            satirlar = [
                (f"Kare {frame_no} / {toplam_kare - 1}   (etiket {tamamlanan + 1} / {toplam_etiket})",
                 (255, 255, 255)),
                ("Fare: kutu çiz | ENTER/BOŞLUK: onayla | b: hedef yok | g: geri al | q: çık",
                 rapor.SARI),
            ]
        rapor.yazilari_ciz(gosterim, satirlar, boyut=16)
        cv2.imshow(PENCERE, gosterim)

        tus = cv2.waitKey(20) & 0xFF
        if tus in (13, 32):   # ENTER veya BOŞLUK
            kutu = gercek_kutu(fare["kutu"], olcek, genislik, yukseklik)
            if kutu is not None:
                return ("kutu", kutu)
            # Kutu çizilmediyse veya çok küçükse onay kabul edilmez
        elif tus == ord("b"):
            return ("bos", None)
        elif tus == ord("g") and not yeniden:
            return ("geri", None)
        elif tus == ord("s") and yeniden:
            return ("koru", None)
        elif tus in (ord("q"), 27):   # q veya ESC
            return ("cik", None)


def gercek_kutu(cizilen, olcek, genislik, yukseklik):
    """Gösterim koordinatındaki kutuyu videonun gerçek koordinatına çevirir.

    Girdi:
        cizilen (tuple | None): (x0, y0, x1, y1) - sürüklemenin iki köşesi.
        olcek (float): Gösterimde kullanılan küçültme oranı.
        genislik, yukseklik (int): Videonun gerçek boyutları.

    Çıktı:
        tuple | None: (x, y, w, h) veya kutu yoksa / çok küçükse None.

    Örnek:
        >>> gercek_kutu((50, 40, 10, 20), 0.5, 1920, 1080)
        (20, 40, 80, 40)
    """
    if cizilen is None:
        return None
    x0, y0, x1, y1 = cizilen

    # Köşeleri gerçek boyuta çevir ve kare içine sınırla
    sol = min(max(int(min(x0, x1) / olcek), 0), genislik)
    sag = min(max(int(max(x0, x1) / olcek), 0), genislik)
    ust = min(max(int(min(y0, y1) / olcek), 0), yukseklik)
    alt = min(max(int(max(y0, y1) / olcek), 0), yukseklik)

    if sag - sol < 3 or alt - ust < 3:
        return None
    return (sol, ust, sag - sol, alt - ust)


def etiketle(video_yolu, adim, gt_yolu):
    """Videoyu her 'adim' karede bir göstererek etiketleme oturumunu yürütür."""
    cap = cv2.VideoCapture(video_yolu)
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {video_yolu}")
    toplam_kare = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    etiketlenecekler = list(range(0, toplam_kare, adim))   # 0, adim, 2*adim, ...
    etiketler = etiketleri_oku(gt_yolu)
    sira = siradaki_kare(etiketlenecekler, etiketler)
    if sira > 0:
        print(f"Kaldığı yerden devam ediliyor: {sira} etiket zaten var.")

    while sira < len(etiketlenecekler):
        frame_no = etiketlenecekler[sira]
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
        okundu, kare = cap.read()
        if not okundu:
            break

        karar, kutu = kareyi_etiketle(kare, frame_no, toplam_kare, sira, len(etiketlenecekler))

        if karar == "kutu":
            etiketler[frame_no] = kutu
            sira += 1
        elif karar == "bos":
            etiketler[frame_no] = None
            sira += 1
        elif karar == "geri":
            if sira > 0:
                sira -= 1
                etiketler.pop(etiketlenecekler[sira], None)   # son etiketi sil
        elif karar == "cik":
            break

        etiketleri_kaydet(gt_yolu, etiketler)   # her adımda kaydet

    cap.release()
    cv2.destroyAllWindows()
    etiketleri_kaydet(gt_yolu, etiketler)
    print(f"{len(etiketler)} / {len(etiketlenecekler)} kare etiketlendi. Dosya: {gt_yolu}")


# ---------------------------------------------------------------------------
# Belirli kareleri yeniden etiketleme (--kare)
# ---------------------------------------------------------------------------

def satir_metni(frame_no, kutu):
    """Bir GT satırının metnini üretir (etiketleri_kaydet ile aynı biçim).

    Örnek:
        >>> satir_metni(210, (0, 160, 63, 416)), satir_metni(220, None)
        ('210,0,160,63,416', '220,,,,')
    """
    if kutu is None:
        return f"{frame_no},,,,"
    return f"{frame_no}," + ",".join(str(int(d)) for d in kutu)


def yedek_al(gt_yolu, yedek_klasoru=None):
    """GT dosyasının zaman damgalı bir kopyasını yedek klasörüne alır; yolu döndürür.

    yedek_klasoru verilmezse YEDEK_KLASORU (ground_truth/yedekler) kullanılır.
    """
    if yedek_klasoru is None:
        yedek_klasoru = YEDEK_KLASORU
    os.makedirs(yedek_klasoru, exist_ok=True)
    govde = os.path.splitext(os.path.basename(gt_yolu))[0]
    zaman = time.strftime("%Y%m%d_%H%M%S")
    yedek_yolu = os.path.join(yedek_klasoru, f"{govde}_{zaman}.csv")
    sayac = 1
    while os.path.exists(yedek_yolu):   # aynı saniyede ikinci yedek: üzerine yazma
        yedek_yolu = os.path.join(yedek_klasoru, f"{govde}_{zaman}_{sayac}.csv")
        sayac += 1
    shutil.copyfile(gt_yolu, yedek_yolu)
    return yedek_yolu


def satirlari_degistir(gt_yolu, degisiklikler):
    """GT dosyasında yalnızca verilen karelerin satırlarını değiştirir.

    Dosya metin olarak okunur; yalnızca kare numarası 'degisiklikler'
    sözlüğünde olan satırlar yeniden yazılır. Diğer satırlar, satır sırası ve
    satır sonları (LF / CRLF) birebir korunur.

    Girdi:
        degisiklikler (dict): {frame: (x, y, w, h) veya None (boş)}

    Hata:
        Değiştirilecek kare dosyada yoksa ValueError fırlatılır (dosyaya dokunulmaz).
    """
    with open(gt_yolu, "rb") as dosya:
        satirlar = dosya.read().decode("utf-8").split("\n")

    bulunan = set()
    for sira, satir in enumerate(satirlar[1:], start=1):   # ilk satır başlıktır
        icerik = satir.rstrip("\r")
        if not icerik:
            continue
        frame_no = int(icerik.split(",")[0])
        if frame_no in degisiklikler:
            satir_sonu = "\r" if satir.endswith("\r") else ""
            satirlar[sira] = satir_metni(frame_no, degisiklikler[frame_no]) + satir_sonu
            bulunan.add(frame_no)

    eksik = sorted(set(degisiklikler) - bulunan)
    if eksik:
        raise ValueError(f"Bu kareler GT dosyasında yok: {eksik}")

    with open(gt_yolu, "wb") as dosya:
        dosya.write("\n".join(satirlar).encode("utf-8"))


def yeniden_etiketle(video_yolu, kareler, gt_yolu):
    """Yalnızca verilen kareleri açar, kararları toplar ve değişen satırları yazar.

    Çıktı:
        dict: {frame: yeni değer} - gerçekten değişen kareler (boşsa dosyaya yazılmaz).
    """
    if not os.path.exists(gt_yolu):
        raise FileNotFoundError(f"GT dosyası bulunamadı: {gt_yolu}. Önce videoyu etiketleyin.")

    etiketler = etiketleri_oku(gt_yolu)
    olmayanlar = [k for k in kareler if k not in etiketler]
    if olmayanlar:
        raise ValueError(f"Bu kareler GT dosyasında etiketli değil: {olmayanlar}. "
                         f"Yalnızca dosyada bulunan kareler yeniden etiketlenebilir "
                         f"(örneğin her 10 karede bir: 0, 10, 20, ...).")

    cap = cv2.VideoCapture(video_yolu)
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {video_yolu}")
    toplam_kare = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    degisiklikler = {}
    for sira, frame_no in enumerate(kareler):
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
        okundu, kare = cap.read()
        if not okundu:
            print(f"UYARI: kare {frame_no} okunamadı, atlandı.")
            continue

        karar, kutu = kareyi_etiketle(kare, frame_no, toplam_kare, sira, len(kareler),
                                      yeniden=True, mevcut=etiketler[frame_no])
        if karar == "cik":
            break
        if karar == "kutu" and kutu != etiketler[frame_no]:
            degisiklikler[frame_no] = kutu
        elif karar == "bos" and etiketler[frame_no] is not None:
            degisiklikler[frame_no] = None
        # "koru" veya aynı değer: değişiklik yok

    cap.release()
    cv2.destroyAllWindows()

    if not degisiklikler:
        print("Hiçbir etiket değişmedi; dosyaya yazılmadı.")
        return degisiklikler

    yedek_yolu = yedek_al(gt_yolu)
    satirlari_degistir(gt_yolu, degisiklikler)
    print(f"Yedek: {yedek_yolu}")
    for frame_no, yeni in sorted(degisiklikler.items()):
        print(f"  kare {frame_no}: {satir_metni(frame_no, etiketler[frame_no])} -> "
              f"{satir_metni(frame_no, yeni)}")
    return degisiklikler


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # Türkçe karakterler için

    ayristirici = argparse.ArgumentParser(description="Ground-truth etiketleme aracı")
    ayristirici.add_argument("video", help="Etiketlenecek video, örn. videolar/S1_normal_06.mp4")
    ayristirici.add_argument("--adim", type=int, default=10,
                             help="Kaç karede bir etiketleneceği (varsayılan: 10)")
    ayristirici.add_argument("--kare", type=int, nargs="+",
                             help="Yalnızca bu kareleri yeniden etiketle, örn. --kare 210 550")
    args = ayristirici.parse_args()

    gt_yolu = veri_seti_listesi.gt_yolu_bul(os.path.basename(args.video))
    if args.kare:
        try:
            yeniden_etiketle(args.video, args.kare, gt_yolu)
        except (ValueError, FileNotFoundError) as hata:
            print(f"HATA: {hata}")
            sys.exit(1)
    else:
        etiketle(args.video, args.adim, gt_yolu)


if __name__ == "__main__":
    main()
