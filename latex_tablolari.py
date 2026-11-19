"""
latex_tablolari.py - LaTeX raporu için sayısal tabloları, makroları ve şekilleri üretir
======================================================================================

Amaç:
    rapor/latex/ altındaki teknik raporda HİÇBİR deney sayısı elle yazılmaz.
    Bu betik ciktilar/ klasöründeki sonuçlardan şunları üretir:

        rapor/latex/uretilen/degerler.tex   \\degerTanimla{anahtar}{değer} satırları
                                             (metinde \\deger{anahtar} ile kullanılır)
        rapor/latex/uretilen/tablo_*.tex    tüm sayısal tablolar
        rapor/latex/uretilen/sekil_*.tex    şekil ekleme parçacıkları
        rapor/latex/sekiller/*.png          rapora kopyalanan görseller

    Deneyler yeniden çalıştırılıp bu betik tekrar çalıştırıldığında, elle
    yazılan bölüm dosyalarına dokunmadan rapordaki bütün sayılar güncellenir.

    Kod sabitleri (eşikler, filtre parametreleri) de buradan okunur; böylece
    metin ile kod hiçbir zaman birbirinden ayrışmaz.

Sayı biçimi: Türkçe ondalık virgül (0,677).

Çalıştırma (deneyler bittikten sonra):
    python latex_tablolari.py
"""

import os
import re
import shutil
import sys

import numpy as np
import pandas as pd

import deney_calistir
import dogrulama
import kalman_tahmin
import on_isleme
import sentetik_video
import takip_oturumu
import veri_seti_indir
import veri_seti_listesi

LATEX_KLASORU = os.path.join("rapor", "latex")
URETILEN = os.path.join(LATEX_KLASORU, "uretilen")
SEKILLER = os.path.join(LATEX_KLASORU, "sekiller")
CIKTI = "ciktilar"

# Yöntem adı -> makro anahtarındaki kısa ad
YONTEM_ANAHTARI = {"CSRT": "CSRT", "CSRT+Kalman": "CSRTK", "KCF": "KCF", "KCF+Kalman": "KCFK"}
YONTEMLER = list(YONTEM_ANAHTARI)
FILTRE_ADLARI = {"yok": "Yok", "gauss": "Gauss", "medyan": "Medyan", "bilateral": "Bilateral",
                 "keskinlestirme": "Keskinleştirme", "clahe": "CLAHE"}
KAYNAK_ANAHTARI = {"sentetik": "sentetik", "OTB": "otb", "kendi çekimim": "kendi"}
KAYNAK_ADI = {"sentetik": "Sentetik", "OTB": "OTB", "kendi çekimim": "Kendi çekim"}


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------

def sayi(deger, basamak=3, isaret=False):
    """Sayıyı Türkçe ondalık virgülle metne çevirir (NaN için '--')."""
    if deger is None or (isinstance(deger, float) and np.isnan(deger)):
        return "--"
    if round(deger, basamak) == 0:
        deger = 0.0   # -0,00 gibi gösterimleri önle
    metin = f"{deger:+.{basamak}f}" if isaret else f"{deger:.{basamak}f}"
    # Eksi ve artı işaretleri matematik kipinde yazılır (yazı tipinde \textminus yok)
    metin = metin.replace(".", "{,}").replace("-", "$-$").replace("+", "$+$")
    return metin


def tam(deger):
    """Tam sayı metni."""
    return str(int(round(float(deger))))


def video_anahtari(video_adi):
    """'S4_cikis_07.mp4' -> 'S4cikis07' (makro anahtarında alt çizgi kullanmamak için)."""
    return os.path.splitext(video_adi)[0].replace("_", "")


def latex_kacis(metin):
    """Tablo hücresi için özel karakterleri kaçırır."""
    for eski, yeni in [("\\", "\\textbackslash "), ("_", "\\_"), ("%", "\\%"), ("&", "\\&"),
                       ("#", "\\#")]:
        metin = metin.replace(eski, yeni)
    return metin


class DegerYazici:
    """\\degerTanimla satırlarını toplar ve dosyaya yazar."""

    def __init__(self):
        self.satirlar = []

    def ekle(self, anahtar, deger):
        self.satirlar.append(f"\\degerTanimla{{{anahtar}}}{{{deger}}}")

    def yaz(self, yol):
        with open(yol, "w", encoding="utf-8", newline="\n") as dosya:
            dosya.write("% Bu dosya latex_tablolari.py tarafından üretilir; elle değiştirmeyin.\n")
            dosya.write("\n".join(self.satirlar) + "\n")


def tablo_yaz(ad, icerik):
    """Üretilen bir tabloyu uretilen/ klasörüne yazar."""
    with open(os.path.join(URETILEN, ad), "w", encoding="utf-8", newline="\n") as dosya:
        dosya.write("% Bu dosya latex_tablolari.py tarafından üretilir; elle değiştirmeyin.\n")
        dosya.write(icerik.strip() + "\n")


def kalin_hucre(hucre):
    """Tablo başlık hücresini kalın yazar (\\multicolumn içeriği de kalın olur)."""
    hucre = hucre.strip()
    if not hucre:
        return hucre
    if hucre.startswith("\\multicolumn"):
        return re.sub(r"^(\\multicolumn\{\d+\}\{[^}]*\}\{)", r"\1\\bfseries ", hucre)
    return "\\textbf{" + hucre + "}"


def kalin_satir(hucreler):
    """Başlık hücrelerini kalın yazıp ' & ' ile birleştirir."""
    return " & ".join(kalin_hucre(h) for h in hucreler)


def tablo_ortami(etiket, baslik, sutunlar, basliklar, satirlar, genis=False, kucuk=True, not_=None,
                 sigdir=False):
    """booktabs tablosu üretir (tek sütun düzeni; başlık tablonun üstünde).

    genis, sigdir: eski iki sütunlu düzenden kalan parametreler; tek sütunda
    tüm tablolar metin genişliğine sığdığı için artık etkisizdir.
    """
    govde = ["\\begin{table}[!htbp]", "\\centering"]
    if kucuk:
        govde.append("\\small")
    govde += [f"\\caption{{{baslik}}}", f"\\label{{{etiket}}}",
              "\\setlength{\\tabcolsep}{5pt}",
              # Yalnızca metin genişliğini aşan tablolar küçültülür
              "\\begin{adjustbox}{max width=\\linewidth}",
              f"\\begin{{tabular}}{{{sutunlar}}}", "\\toprule",
              kalin_satir(basliklar) + " \\\\", "\\midrule"]
    for satir in satirlar:
        govde.append(satir if satir.startswith("\\") else satir + " \\\\")
    govde += ["\\bottomrule", "\\end{tabular}", "\\end{adjustbox}"]
    if not_:
        govde.append(f"\\\\[2pt]\\parbox{{\\linewidth}}{{\\footnotesize {not_}}}")
    govde.append("\\end{table}")
    return "\n".join(govde)


def sekil_kopyala(kaynak, hedef_ad):
    """Görseli rapor/latex/sekiller/ altına kopyalar; hedef adı döndürür."""
    shutil.copyfile(kaynak, os.path.join(SEKILLER, hedef_ad))
    return hedef_ad


def sekil_yaz(ad, dosya, baslik, etiket, genislik="\\linewidth"):
    """Tek görselli şekil parçacığı yazar (başlık şeklin altında)."""
    tablo_yaz(ad, "\n".join([
        "\\begin{figure}[!htbp]", "\\centering",
        f"\\includegraphics[width={genislik}]{{sekiller/{dosya}}}",
        f"\\caption{{{baslik}}}", f"\\label{{{etiket}}}", "\\end{figure}"]))


def alt_sekil(dosya, alt_baslik, genislik="0.48\\textwidth"):
    """Yan yana alt şekil: (a), (b) etiketli ve başlığı panelin altında ortalı."""
    return "\n".join([
        f"\\begin{{subfigure}}[t]{{{genislik}}}", "\\centering",
        f"\\includegraphics[width=\\linewidth]{{sekiller/{dosya}}}",
        f"\\caption{{{alt_baslik}}}", "\\end{subfigure}"])


# ---------------------------------------------------------------------------
# Veri yükleme
# ---------------------------------------------------------------------------

def verileri_oku():
    v = {}
    v["liste"] = pd.read_csv(os.path.join("veri_seti", "liste.csv"))
    v["ana"] = pd.read_csv(os.path.join(CIKTI, "degerlendirme_sonuclari.csv"))
    v["esik"] = pd.read_csv(os.path.join(CIKTI, "kcf_esik_deneyi.csv"))
    v["esik_ozet"] = pd.read_csv(os.path.join(CIKTI, "kcf_esik_ozeti.csv"))
    v["filtre"] = pd.read_csv(os.path.join(CIKTI, "filtre_deneyi", "filtre_sonuclari.csv"))
    v["filtre_ozet"] = pd.read_csv(os.path.join(CIKTI, "filtre_deneyi", "filtre_ozeti.csv"))
    v["filtre_sure"] = pd.read_csv(os.path.join(CIKTI, "filtre_deneyi", "filtre_sure_olcumu.csv"))
    v["tarama"] = pd.read_csv(os.path.join(CIKTI, "parametre_taramasi", "tarama_sonuclari.csv"))
    v["tarama_ozet"] = pd.read_csv(os.path.join(CIKTI, "parametre_taramasi", "tarama_ozeti.csv"))
    harita = veri_seti_listesi.kaynak_haritasini_oku()
    for ad in ("ana", "filtre", "tarama", "esik"):
        v[ad]["kaynak_turu"] = v[ad]["video"].apply(lambda x: veri_seti_listesi.kaynak_turu(x, harita))
    v["liste"]["kaynak_turu"] = v["liste"]["video"].apply(
        lambda x: veri_seti_listesi.kaynak_turu(x, harita))
    return v


def kare_tablolari(ana):
    """Her ana deney koşusu için kare kare karşılaştırma tablosunu hazırlar."""
    tablolar = {}
    for _, satir in ana.iterrows():
        gt_yolu = veri_seti_listesi.gt_yolu_bul(satir["video"])
        tablolar[(satir["video"], satir["yontem"])] = dogrulama.kare_karsilastir(satir["takip_csv"], gt_yolu)
    return tablolar


# ---------------------------------------------------------------------------
# Değer (makro) üretimi
# ---------------------------------------------------------------------------

METRIKLER = {"iou": ("ortalama_iou", 3), "basari": ("basari_orani", 3), "hassasiyet": ("hassasiyet", 3),
             "loss": ("track_loss_yuzdesi", 1), "yanlis": ("yanlis_takip_sayisi", 2),
             "kayma": ("kayma_yuzdesi", 2), "merkez": ("ortalama_merkez_hatasi", 1),
             "fps": ("fps_islem", 1)}


def kod_sabitleri(d):
    """Kod sabitlerini makro olarak yazar (metin ile kod ayrışmasın)."""
    d.ekle("param/iouesik", sayi(dogrulama.IOU_ESIGI, 1))
    d.ekle("param/merkezesik", tam(dogrulama.MERKEZ_ESIGI))
    d.ekle("param/kaymaesik", sayi(dogrulama.KAYMA_IOU_ESIGI, 1))
    d.ekle("param/eslesmeesik", sayi(kalman_tahmin.ESLESME_ESIGI, 2))
    d.ekle("param/tahminpenceresi", tam(kalman_tahmin.TAHMIN_PENCERESI))
    d.ekle("param/sicrama", sayi(takip_oturumu.SICRAMA_KATSAYISI, 1))
    d.ekle("param/otbfps", tam(veri_seti_indir.OTB_FPS))
    d.ekle("param/gausscekirdek", f"{on_isleme.GAUSS_CEKIRDEK[0]}\\times{on_isleme.GAUSS_CEKIRDEK[1]}")
    d.ekle("param/gausssigma", sayi(on_isleme.GAUSS_SIGMA, 1))
    d.ekle("param/medyanpencere", tam(on_isleme.MEDYAN_PENCERE))
    d.ekle("param/bilateralcap", tam(on_isleme.BILATERAL_CAP))
    d.ekle("param/bilateralrenk", tam(on_isleme.BILATERAL_SIGMA_RENK))
    d.ekle("param/bilateraluzay", tam(on_isleme.BILATERAL_SIGMA_UZAY))
    d.ekle("param/keskink", sayi(on_isleme.KESKINLESTIRME_K, 1))
    d.ekle("param/claheclip", sayi(on_isleme.CLAHE_KIRPMA, 1))
    d.ekle("param/claheizgara", f"{on_isleme.CLAHE_IZGARA[0]}\\times{on_isleme.CLAHE_IZGARA[1]}")
    d.ekle("param/sentetikkare", tam(sentetik_video.KARE_SAYISI))
    d.ekle("param/sentetikcoz", f"{sentetik_video.GENISLIK}\\times{sentetik_video.YUKSEKLIK}")
    d.ekle("param/sentetiknesne", f"{sentetik_video.NESNE_G}\\times{sentetik_video.NESNE_Y}")


def veri_seti_degerleri(d, v):
    liste = v["liste"]
    d.ekle("veri/toplam", tam(len(liste)))
    for tur, anahtar in KAYNAK_ANAHTARI.items():
        d.ekle(f"veri/{anahtar}", tam((liste["kaynak_turu"] == tur).sum()))
    for kod in ["S1", "S2", "S3", "S4", "S5"]:
        d.ekle(f"veri/{kod}", tam(liste["video"].str.startswith(kod).sum()))
    d.ekle("veri/karetoplam", tam(liste["kare_sayisi"].sum()))
    gt_kare = gt_bos = 0
    for video in liste["video"]:
        gt = pd.read_csv(veri_seti_listesi.gt_yolu_bul(video))
        gt_kare += len(gt)
        gt_bos += int(gt["x"].isna().sum())
    d.ekle("veri/gtkare", tam(gt_kare))
    d.ekle("veri/gtbos", tam(gt_bos))
    kendi = liste[liste["kaynak_turu"] == "kendi çekimim"]
    d.ekle("veri/kendisure", sayi(kendi["sure_s"].sum(), 1))
    d.ekle("veri/kosuana", tam(len(v["ana"])))
    d.ekle("veri/kosuesik", tam(len(v["esik"])))
    d.ekle("veri/kosufiltre", tam(len(v["filtre"])))
    d.ekle("veri/kosutarama", tam(len(v["tarama"])))


def ana_degerleri(d, v, kareler):
    ana = v["ana"]
    # Genel ortalamalar
    for yontem, k in YONTEM_ANAHTARI.items():
        secim = ana[ana["yontem"] == yontem]
        for anahtar, (sutun, basamak) in METRIKLER.items():
            d.ekle(f"ana/{k}/{anahtar}", sayi(secim[sutun].mean(), basamak))
        # Başarı eğrisi AUC ve 20 px hassasiyeti (tüm GT'li kareler birlikte)
        ioular, hatalar = [], []
        for (video, ymt), tablo in kareler.items():
            if ymt != yontem:
                continue
            gt_li = tablo[tablo["durum"].isin(dogrulama.GT_DOLU_DURUMLARI)]
            ioular += gt_li["iou"].tolist()
            hatalar += gt_li["merkez_hatasi"].astype(float).fillna(float("inf")).tolist()
        _, _, auc = dogrulama.basari_egrisi(ioular)
        _, oranlar = dogrulama.hassasiyet_egrisi(hatalar)
        d.ekle(f"ana/{k}/auc", sayi(auc, 3))
        d.ekle(f"ana/{k}/p20", sayi(oranlar[dogrulama.MERKEZ_ESIGI], 3))
        d.ekle(f"ana/{k}/yenidentespit", tam(secim["yeniden_tespit_sayisi"].sum()))

    # Senaryo ve kaynak ortalamaları
    for kod in ["S1", "S2", "S3", "S4", "S5"]:
        for yontem, k in YONTEM_ANAHTARI.items():
            secim = ana[(ana["video"].str.startswith(kod)) & (ana["yontem"] == yontem)]
            for anahtar, (sutun, basamak) in METRIKLER.items():
                d.ekle(f"senaryo/{kod}/{k}/{anahtar}", sayi(secim[sutun].mean(), basamak))
    for tur, ka in KAYNAK_ANAHTARI.items():
        for yontem, k in YONTEM_ANAHTARI.items():
            secim = ana[(ana["kaynak_turu"] == tur) & (ana["yontem"] == yontem)]
            for anahtar, (sutun, basamak) in METRIKLER.items():
                d.ekle(f"kaynak/{ka}/{k}/{anahtar}", sayi(secim[sutun].mean(), basamak))

    # Video bazında değerler
    for _, satir in ana.iterrows():
        va = video_anahtari(satir["video"])
        k = YONTEM_ANAHTARI[satir["yontem"]]
        for anahtar, (sutun, basamak) in METRIKLER.items():
            d.ekle(f"video/{va}/{k}/{anahtar}", sayi(satir[sutun], basamak))
        d.ekle(f"video/{va}/{k}/yenidentespit", tam(satir["yeniden_tespit_sayisi"]))
        tablo = kareler[(satir["video"], satir["yontem"])]
        d.ekle(f"video/{va}/{k}/yanliskare", tam((tablo["durum"] == "yanlis_takip").sum()))

    # GT'de boş kare sayısı (yanlış takip yorumları için)
    for video in v["liste"]["video"]:
        gt = pd.read_csv(veri_seti_listesi.gt_yolu_bul(video))
        d.ekle(f"gt/{video_anahtari(video)}/bos", tam(gt["x"].isna().sum()))
        d.ekle(f"gt/{video_anahtari(video)}/etiket", tam(len(gt)))

    # KCF / CSRT hız oranı
    csrt = ana[ana["yontem"] == "CSRT"]["fps_islem"].mean()
    kcf = ana[ana["yontem"] == "KCF"]["fps_islem"].mean()
    d.ekle("ana/hizorani", sayi(kcf / csrt, 1))


def esik_degerleri(d, v):
    for _, satir in v["esik_ozet"].iterrows():
        e = {0.5: "05", 0.3: "03", 0.0: "00"}[round(float(satir["esik"]), 1)]
        for anahtar, (sutun, basamak) in METRIKLER.items():
            if sutun in satir:
                d.ekle(f"esik/{e}/{anahtar}", sayi(satir[sutun], basamak))
    for _, satir in v["esik"].iterrows():
        e = {0.5: "05", 0.3: "03", 0.0: "00"}[round(float(satir["esik"]), 1)]
        va = video_anahtari(satir["video"])
        for anahtar in ("iou", "loss", "kayma"):
            sutun, basamak = METRIKLER[anahtar]
            d.ekle(f"esikvideo/{va}/{e}/{anahtar}", sayi(satir[sutun], basamak))
        d.ekle(f"esikvideo/{va}/{e}/yanlis", tam(satir["yanlis_takip_sayisi"]))


def filtre_degerleri(d, v):
    ozet = v["filtre_ozet"]
    tumu = ozet[ozet["senaryo"] == "Tümü"]
    for _, satir in tumu.iterrows():
        on = f"filtre/{satir['tracker']}/{satir['filtre']}"
        for anahtar, (sutun, basamak) in METRIKLER.items():
            if sutun in satir:
                d.ekle(f"{on}/{anahtar}", sayi(satir[sutun], basamak))
        d.ekle(f"{on}/fark", sayi(satir["ortalama_iou_farki"], 3, isaret=True))
        d.ekle(f"{on}/ms", sayi(satir["filtre_ms_kare"], 2))
    for _, satir in ozet[ozet["senaryo"] != "Tümü"].iterrows():
        kod = satir["senaryo"][:2]
        on = f"filtresenaryo/{satir['tracker']}/{satir['filtre']}/{kod}"
        d.ekle(f"{on}/iou", sayi(satir["ortalama_iou"], 3))
        d.ekle(f"{on}/fark", sayi(satir["ortalama_iou_farki"], 3, isaret=True))
    for _, satir in v["filtre_sure"].iterrows():
        d.ekle(f"sure640/{satir['filtre']}", sayi(satir["ms_kare_640x480"], 2))

    # Video bazında filtre farkları ve iyileşen/kötüleşen sayıları
    f = v["filtre"]
    yok = f[f["filtre"] == "yok"].set_index(["video", "tracker"])
    f = f.assign(fark=[r.ortalama_iou - yok.loc[(r.video, r.tracker), "ortalama_iou"] for r in f.itertuples()])
    for r in f.itertuples():
        on = f"fvideo/{video_anahtari(r.video)}/{r.tracker}/{r.filtre}"
        d.ekle(f"{on}/iou", sayi(r.ortalama_iou, 3))
        d.ekle(f"{on}/fark", sayi(r.fark, 3, isaret=True))
        d.ekle(f"{on}/loss", sayi(r.track_loss_yuzdesi, 1))
        d.ekle(f"{on}/kayma", sayi(r.kayma_yuzdesi, 1))
        d.ekle(f"{on}/yanlis", tam(r.yanlis_takip_sayisi))
    for (tracker, filtre), grup in f[f["filtre"] != "yok"].groupby(["tracker", "filtre"]):
        d.ekle(f"filtre/{tracker}/{filtre}/iyilesen", tam((grup["fark"] > 0.02).sum()))
        d.ekle(f"filtre/{tracker}/{filtre}/kotulesen", tam((grup["fark"] < -0.02).sum()))
    return f


def ok_kare_iou(v):
    """Filtre deneyinde yalnızca takibin OK olduğu GT'li karelerdeki ortalama IoU."""
    satirlar = []
    for r in v["filtre"].itertuples():
        tablo = dogrulama.kare_karsilastir(r.takip_csv, veri_seti_listesi.gt_yolu_bul(r.video))
        ok = tablo[tablo["durum"].isin(dogrulama.OK_DURUMLARI)]
        satirlar.append({"video": r.video, "tracker": r.tracker, "filtre": r.filtre,
                         "ok_iou": ok["iou"].mean() if len(ok) else np.nan})
    tablo = pd.DataFrame(satirlar)
    yok = tablo[tablo["filtre"] == "yok"].set_index(["video", "tracker"])["ok_iou"]
    tablo["fark"] = [r.ok_iou - yok[(r.video, r.tracker)] for r in tablo.itertuples()]
    return tablo


def tarama_degerleri(d, v):
    t = v["tarama"]
    yok = v["filtre"][v["filtre"]["filtre"] == "yok"].set_index(["video", "tracker"])["ortalama_iou"]
    t = t.assign(fark=[r.ortalama_iou - yok[(r.video, r.tracker)] for r in t.itertuples()])
    for (filtre, parametre, tracker), grup in t.groupby(["filtre", "parametre", "tracker"]):
        p = sayi(parametre, 1).replace("{,}", "")
        on = f"tarama/{tracker}/{filtre}{p}"
        d.ekle(f"{on}/iou", sayi(grup["ortalama_iou"].mean(), 3))
        d.ekle(f"{on}/fark", sayi(grup["fark"].mean(), 3, isaret=True))
        d.ekle(f"{on}/kayma", sayi(grup["kayma_yuzdesi"].mean(), 2))
        d.ekle(f"{on}/iyilesen", tam((grup["fark"] > 0.02).sum()))
        d.ekle(f"{on}/kotulesen", tam((grup["fark"] < -0.02).sum()))
        d.ekle(f"{on}/ms", sayi(grup["filtre_ms_kare"].mean(), 2))
    for r in t.itertuples():
        p = sayi(r.parametre, 1).replace("{,}", "")
        d.ekle(f"tvideo/{video_anahtari(r.video)}/{r.tracker}/{r.filtre}{p}/fark", sayi(r.fark, 3, isaret=True))
        d.ekle(f"tvideo/{video_anahtari(r.video)}/{r.tracker}/{r.filtre}{p}/kayma", sayi(r.kayma_yuzdesi, 1))
    ozet = v["tarama_ozet"]
    for r in ozet[ozet["senaryo"] != "Tümü"].itertuples():
        p = sayi(r.parametre, 1).replace("{,}", "")
        d.ekle(f"taramasenaryo/{r.tracker}/{r.filtre}{p}/{r.senaryo[:2]}", sayi(r.ortalama_iou, 3))
    # Tutarlılık: tarama (sigma 1, clip 2) ile filtre deneyi aynı mı?
    esles = 0
    for filtre, p in (("gauss", 1.0), ("clahe", 2.0)):
        a = t[(t["filtre"] == filtre) & (t["parametre"] == p)].set_index(["video", "tracker"])["ortalama_iou"]
        b = v["filtre"][v["filtre"]["filtre"] == filtre].set_index(["video", "tracker"])["ortalama_iou"]
        esles += int(((a - b.reindex(a.index)).abs() < 1e-9).sum())
    d.ekle("tarama/tutarli", tam(esles))
    return t


def hiz_tekrari(d, v):
    """Aynı ayarın ayrı çalıştırmalarda ölçülen işlem hızları arasındaki farkı özetler.

    Ana deneydeki CSRT/KCF (Kalman kapalı) ile filtre deneyindeki 'yok' koşuları
    aynı ayardır ama farklı zamanlarda çalıştırılmıştır.
    """
    ana = v["ana"][v["ana"]["kalman"] == "kapalı"].set_index(["video", "tracker"])["fps_islem"]
    yok = v["filtre"][v["filtre"]["filtre"] == "yok"].set_index(["video", "tracker"])["fps_islem"]
    oran = ((yok - ana.reindex(yok.index)).abs() / ana.reindex(yok.index) * 100).dropna()
    d.ekle("hiz/farkmedyan", sayi(oran.median(), 1))
    d.ekle("hiz/farkp75", sayi(oran.quantile(0.75), 1))


def ornek_degerleri(d, v, kareler):
    """Hata analizi örnek karelerinin hangi video/kareden seçildiğini yazar."""
    harita = veri_seti_listesi.kaynak_haritasini_oku()
    oncelik = {"kendi çekimim": 0, "OTB": 1, "sentetik": 2}
    durum_adi = {"yanlis_takip": "yanlış takip", "kayma": "kayma", "kayip": "kayıp"}
    secimler = {}  # senaryo -> (video, yöntem, başarılı örnek karesi)
    for kod in ["S1", "S2", "S3", "S4", "S5"]:
        adaylar = [{"video": vi, "yontem": y, "kareler": t} for (vi, y), t in kareler.items()
                   if vi.startswith(kod) and "Kalman" not in y]
        adaylar.sort(key=lambda a: oncelik.get(veri_seti_listesi.kaynak_turu(a["video"], harita), 1))
        secim = deney_calistir.basarisiz_kare_bul(adaylar)
        if secim:
            deney, satir = secim
            d.ekle(f"ornek/{kod}/kotuvideo", latex_kacis(os.path.splitext(deney["video"])[0]))
            d.ekle(f"ornek/{kod}/kotuyontem", deney["yontem"])
            d.ekle(f"ornek/{kod}/kotukare", tam(satir["frame"]))
            d.ekle(f"ornek/{kod}/kotutur", durum_adi[satir["durum"]])
        for a in adaylar:
            iyi = a["kareler"][a["kareler"]["iou"] >= 0.6]
            if len(iyi):
                orta = a["kareler"]["frame"].median()
                s = iyi.iloc[(iyi["frame"] - orta).abs().argmin()]
                d.ekle(f"ornek/{kod}/iyivideo", latex_kacis(os.path.splitext(a["video"])[0]))
                d.ekle(f"ornek/{kod}/iyiyontem", a["yontem"])
                d.ekle(f"ornek/{kod}/iyikare", tam(s["frame"]))
                d.ekle(f"ornek/{kod}/iyiiou", sayi(s["iou"], 2))
                secimler[kod] = (a["video"], a["yontem"], int(s["frame"]))
                break
    return secimler


def cozumlu_ornek_degerleri(d, secim):
    """Rapordaki çözümlü örnekler için gerçek verilerden ara değerler üretir.

    Örnek (IoU ve merkez hatası) ve örnek (hız): S1 başarılı örnek karesi ve bir
    önceki kare (takip CSV'si ve GT CSV'si). Örnek (frekans yanıtı): ana
    deneylerdeki Gauss çekirdeği (5x5, sigma=1) ve unsharp mask (k=1).
    """
    import cv2

    video, yontem, kare = secim
    ad = os.path.splitext(video)[0]
    takip = pd.read_csv(os.path.join(CIKTI, "deney", f"{ad}_{yontem}.csv")).set_index("frame")
    gt = pd.read_csv(os.path.join("ground_truth", f"{ad}_gt.csv")).set_index("frame")
    t, g = takip.loc[kare], gt.loc[kare]
    kutu_t = (int(t.x), int(t.y), int(t.w), int(t.h))
    kutu_g = (int(g.x), int(g.y), int(g.w), int(g.h))

    d.ekle("hesap/video", latex_kacis(ad))
    d.ekle("hesap/yontem", yontem)
    d.ekle("hesap/kare", tam(kare))
    d.ekle("hesap/onceki", tam(kare - 1))
    for on_ek, kutu in (("gt", kutu_g), ("t", kutu_t)):
        for ad_, deger in zip("xywh", kutu):
            d.ekle(f"hesap/{on_ek}{ad_}", tam(deger))
        d.ekle(f"hesap/{on_ek}alan", tam(kutu[2] * kutu[3]))
        d.ekle(f"hesap/{on_ek}cx", sayi(kutu[0] + kutu[2] / 2, 1))
        d.ekle(f"hesap/{on_ek}cy", sayi(kutu[1] + kutu[3] / 2, 1))
    x1, y1 = max(kutu_g[0], kutu_t[0]), max(kutu_g[1], kutu_t[1])
    x2 = min(kutu_g[0] + kutu_g[2], kutu_t[0] + kutu_t[2])
    y2 = min(kutu_g[1] + kutu_g[3], kutu_t[1] + kutu_t[3])
    kes_w, kes_h = max(0, x2 - x1), max(0, y2 - y1)
    kesisim = kes_w * kes_h
    birlesim = kutu_g[2] * kutu_g[3] + kutu_t[2] * kutu_t[3] - kesisim
    iou = kesisim / birlesim
    # Raporda verilen elle hesap, sistemin kullandığı fonksiyonla aynı olmalı
    assert abs(iou - dogrulama.iou(kutu_g, kutu_t)) < 1e-9
    for anahtar, deger in (("kesx1", x1), ("kesy1", y1), ("kesx2", x2), ("kesy2", y2),
                           ("kesw", kes_w), ("kesh", kes_h), ("kesisim", kesisim),
                           ("birlesim", birlesim)):
        d.ekle(f"hesap/{anahtar}", tam(deger))
    d.ekle("hesap/iou", sayi(iou, 3))
    dx = (kutu_t[0] + kutu_t[2] / 2) - (kutu_g[0] + kutu_g[2] / 2)
    dy = (kutu_t[1] + kutu_t[3] / 2) - (kutu_g[1] + kutu_g[3] / 2)
    hata = float(np.hypot(dx, dy))
    assert abs(hata - dogrulama.merkez_hatasi(kutu_g, kutu_t)) < 1e-9
    # Bu değerler matematik kipinde kullanıldığı için eksi işareti "$-$" değil "-"
    d.ekle("hesap/dx", sayi(dx, 1).replace("$-$", "-"))
    d.ekle("hesap/dy", sayi(dy, 1).replace("$-$", "-"))
    d.ekle("hesap/merkez", sayi(hata, 2))

    # Hız: bir önceki kare ile bu kare (ikisi de OK olmalı)
    o = takip.loc[kare - 1]
    assert o.status == "OK" and t.status == "OK"
    dt = float(t.time_s - o.time_s)
    fps = round(1.0 / dt)  # CSV'deki zaman damgalarından (time_s = kare / fps)
    hdx, hdy = float(t.cx - o.cx), float(t.cy - o.cy)
    mesafe = float(np.hypot(hdx, hdy))
    d.ekle("hesap/ocx", sayi(o.cx, 1))
    d.ekle("hesap/ocy", sayi(o.cy, 1))
    d.ekle("hesap/tcxcsv", sayi(t.cx, 1))
    d.ekle("hesap/tcycsv", sayi(t.cy, 1))
    d.ekle("hesap/hdx", sayi(hdx, 1).replace("$-$", "-"))
    d.ekle("hesap/hdy", sayi(hdy, 1).replace("$-$", "-"))
    d.ekle("hesap/mesafe", sayi(mesafe, 3))
    d.ekle("hesap/fps", tam(fps))
    d.ekle("hesap/hiz", sayi(mesafe * fps, 2))
    d.ekle("hesap/hizcsv", sayi(float(t.speed_px_s), 2))

    # Frekans yanıtı: H(f) = sum g[n] cos(2*pi*f*n), n = -2..2 (simetrik çekirdek)
    cekirdek = cv2.getGaussianKernel(on_isleme.GAUSS_CEKIRDEK[0], on_isleme.GAUSS_SIGMA).ravel()
    merkez = len(cekirdek) // 2
    for n in range(merkez + 1):
        d.ekle(f"hesap/g{n}", sayi(cekirdek[merkez + n], 4))
    k = on_isleme.KESKINLESTIRME_K
    for etiket, f in (("ceyrek", 0.25), ("yarim", 0.5)):
        h = sum(cekirdek[merkez + n] * np.cos(2 * np.pi * f * n) for n in range(-merkez, merkez + 1))
        d.ekle(f"hesap/H{etiket}", sayi(h, 4))
        d.ekle(f"hesap/U{etiket}", sayi(1 + k * (1 - h), 4))
    d.ekle("hesap/k", sayi(k, 1))


# ---------------------------------------------------------------------------
# Tablolar
# ---------------------------------------------------------------------------

def tablolar_uret(v, f_fark, ok_tablo, t_fark):
    ana = v["ana"]
    liste = v["liste"]

    # 1) Senaryo x kaynak dağılımı
    satirlar = []
    for kod, ad in veri_seti_listesi.SENARYO_ACIKLAMALARI.items():
        s = liste[liste["video"].str.startswith(kod)]
        sayilar = [tam((s["kaynak_turu"] == tur).sum()) for tur in KAYNAK_ANAHTARI]
        satirlar.append(" & ".join([latex_kacis(ad.replace(f"{kod} - ", f"{kod}: "))] + sayilar + [tam(len(s))]))
    satirlar.append("\\midrule")
    satirlar.append(" & ".join(["Toplam"] + [tam((liste["kaynak_turu"] == t).sum()) for t in KAYNAK_ANAHTARI]
                               + [tam(len(liste))]))
    tablo_yaz("tablo_veri_dagilimi.tex", tablo_ortami(
        "tab:veridagilimi", "Senaryolara ve kaynak türüne göre video sayıları", "lrrrr",
        ["Senaryo", "Sentetik", "OTB", "Kendi", "Toplam"], satirlar))

    # 2) Ana deney genel tablo
    satirlar = []
    for yontem, k in YONTEM_ANAHTARI.items():
        s = ana[ana["yontem"] == yontem]
        satirlar.append(" & ".join([yontem.replace("+", "+"),
                                    sayi(s["ortalama_iou"].mean()), f"\\deger{{ana/{k}/auc}}",
                                    sayi(s["basari_orani"].mean()), sayi(s["hassasiyet"].mean()),
                                    sayi(s["track_loss_yuzdesi"].mean(), 1),
                                    sayi(s["kayma_yuzdesi"].mean(), 2),
                                    sayi(s["yanlis_takip_sayisi"].mean(), 2),
                                    sayi(s["fps_islem"].mean(), 1)]))
    tablo_yaz("tablo_ana_genel.tex", tablo_ortami(
        "tab:anagenel",
        f"Ana deney: {len(liste)} videonun ortalaması (kare/s: işlem hızı; yanlış takip: video başına kare)",
        "lrrrrrrrr",
        ["Yöntem", "IoU", "AUC", "Başarı", "Hass.", "Kayıp \\%", "Kayma \\%", "Yanlış", "kare/s"],
        satirlar, genis=True))

    # 3) Senaryolara göre (geniş)
    satirlar = []
    for kod, ad in veri_seti_listesi.SENARYO_ACIKLAMALARI.items():
        hucreler = [latex_kacis(kod)]
        for metrik, basamak in (("ortalama_iou", 3), ("track_loss_yuzdesi", 1), ("kayma_yuzdesi", 1)):
            for yontem in YONTEMLER:
                s = ana[(ana["video"].str.startswith(kod)) & (ana["yontem"] == yontem)]
                hucreler.append(sayi(s[metrik].mean(), basamak))
        satirlar.append(" & ".join(hucreler))
    basliklar = ["Sen.", "\\multicolumn{4}{c}{Ortalama IoU}", "\\multicolumn{4}{c}{Track-loss (\\%)}",
                 "\\multicolumn{4}{c}{Kayma (\\%)}"]
    alt = " & ".join([""] + ["CSRT", "C+K", "KCF", "K+K"] * 3) + " \\\\"
    icerik = tablo_ortami("tab:anasenaryo",
                          "Senaryolara göre ana deney sonuçları (C+K: CSRT+Kalman, K+K: KCF+Kalman)",
                          "l" + "rrrr" * 3, basliklar, [alt + "\n\\midrule"] + satirlar, genis=True)
    icerik = icerik.replace(alt + "\n\\midrule \\\\", alt + "\n\\midrule")
    tablo_yaz("tablo_ana_senaryo.tex", icerik)

    # 4) Kaynak türüne göre
    satirlar = []
    for tur in KAYNAK_ANAHTARI:
        for yontem in YONTEMLER:
            s = ana[(ana["kaynak_turu"] == tur) & (ana["yontem"] == yontem)]
            satirlar.append(" & ".join([KAYNAK_ADI[tur] if yontem == "CSRT" else "", yontem,
                                        sayi(s["ortalama_iou"].mean()), sayi(s["basari_orani"].mean()),
                                        sayi(s["track_loss_yuzdesi"].mean(), 1),
                                        sayi(s["kayma_yuzdesi"].mean(), 1),
                                        sayi(s["yanlis_takip_sayisi"].mean(), 1),
                                        sayi(s["fps_islem"].mean(), 1)]))
        satirlar.append("\\midrule")
    satirlar = satirlar[:-1]
    tablo_yaz("tablo_kaynak.tex", tablo_ortami(
        "tab:kaynak", "Kaynak türüne göre ortalamalar", "llrrrrrr",
        ["Kaynak", "Yöntem", "IoU", "Başarı", "Kayıp\\%", "Kayma\\%", "Yanlış", "kare/s"], satirlar, sigdir=True))

    # 5) Kendi çekimlerimiz
    satirlar = []
    for video in liste[liste["kaynak_turu"] == "kendi çekimim"]["video"]:
        for yontem in YONTEMLER:
            s = ana[(ana["video"] == video) & (ana["yontem"] == yontem)].iloc[0]
            satirlar.append(" & ".join([latex_kacis(os.path.splitext(video)[0]) if yontem == "CSRT" else "",
                                        yontem, sayi(s["ortalama_iou"]), sayi(s["basari_orani"]),
                                        sayi(s["track_loss_yuzdesi"], 1), sayi(s["kayma_yuzdesi"], 1),
                                        tam(s["yanlis_takip_sayisi"]), sayi(s["fps_islem"], 1)]))
        satirlar.append("\\midrule")
    tablo_yaz("tablo_kendi.tex", tablo_ortami(
        "tab:kendi", "Kendi çekimlerimizde (S4) ana deney sonuçları", "llrrrrrr",
        ["Video", "Yöntem", "IoU", "Başarı", "Kayıp\\%", "Kayma\\%", "Yanlış", "kare/s"], satirlar[:-1], sigdir=True))

    # 6) KCF eşik deneyi
    satirlar = []
    for _, s in v["esik_ozet"].iterrows():
        satirlar.append(" & ".join([sayi(s["esik"], 1), sayi(s["ortalama_iou"]), sayi(s["basari_orani"]),
                                    sayi(s["hassasiyet"]), sayi(s["track_loss_yuzdesi"], 1),
                                    sayi(s["yanlis_takip_sayisi"], 2), sayi(s["kayma_yuzdesi"], 2)]))
    tablo_yaz("tablo_kcf_esik.tex", tablo_ortami(
        "tab:kcfesik", "KCF kayıp eşiği (\\texttt{detect\\_thresh}) deneyi, Kalman kapalı",
        "rrrrrrr", ["Eşik", "IoU", "Başarı", "Hass.", "Kayıp\\%", "Yanlış", "Kayma\\%"], satirlar))

    # 7) Filtre genel tablosu (geniş)
    ozet = v["filtre_ozet"]
    tumu = ozet[ozet["senaryo"] == "Tümü"]
    satirlar = []
    for tracker in ("CSRT", "KCF"):
        for filtre in on_isleme.FILTRELER:
            s = tumu[(tumu["tracker"] == tracker) & (tumu["filtre"] == filtre)].iloc[0]
            ok = ok_tablo[(ok_tablo["tracker"] == tracker) & (ok_tablo["filtre"] == filtre)]
            if filtre == "yok":
                iyi_kotu = "--"
            else:
                g = f_fark[(f_fark["tracker"] == tracker) & (f_fark["filtre"] == filtre)]
                iyi_kotu = f"{(g['fark'] > 0.02).sum()} / {(g['fark'] < -0.02).sum()}"
            satirlar.append(" & ".join([tracker if filtre == "yok" else "", FILTRE_ADLARI[filtre],
                                        sayi(s["ortalama_iou"]),
                                        "--" if filtre == "yok" else sayi(s["ortalama_iou_farki"], 3, True),
                                        iyi_kotu, sayi(ok["ok_iou"].mean()), sayi(s["basari_orani"]),
                                        sayi(s["track_loss_yuzdesi"], 1), sayi(s["kayma_yuzdesi"], 2),
                                        sayi(s["yanlis_takip_sayisi"], 2), sayi(s["fps_islem"], 1),
                                        sayi(s["filtre_ms_kare"], 2)]))
        satirlar.append("\\midrule")
    tablo_yaz("tablo_filtre_genel.tex", tablo_ortami(
        "tab:filtregenel",
        f"Ön işleme filtresi deneyi: {len(liste)} videonun ortalaması (Kalman kapalı). İyi/kötü: IoU "
        "farkı $>+0{,}02$ / $<-0{,}02$ olan video sayısı; OK-IoU: yalnızca takibin başarılı olduğu "
        "karelerde IoU; ms: filtrenin kare başına süresi (videonun kendi çözünürlüğünde)",
        "llrrrrrrrrrr",
        ["Tracker", "Filtre", "IoU", "Fark", "İyi/Kötü", "OK-IoU", "Başarı", "Kayıp\\%", "Kayma\\%",
         "Yanlış", "kare/s", "ms"], satirlar[:-1], genis=True))

    # 8) Filtre farkı senaryolara göre (geniş)
    satirlar = []
    for tracker in ("CSRT", "KCF"):
        for filtre in on_isleme.FILTRELER[1:]:
            hucreler = [tracker if filtre == "gauss" else "", FILTRE_ADLARI[filtre]]
            for kod in ["S1", "S2", "S3", "S4", "S5"]:
                s = ozet[(ozet["tracker"] == tracker) & (ozet["filtre"] == filtre) & (ozet["senaryo"].str.startswith(kod))]
                hucreler.append(sayi(s["ortalama_iou_farki"].iloc[0], 3, True))
            s = tumu[(tumu["tracker"] == tracker) & (tumu["filtre"] == filtre)]
            hucreler.append(sayi(s["ortalama_iou_farki"].iloc[0], 3, True))
            satirlar.append(" & ".join(hucreler))
        satirlar.append("\\midrule")
    tablo_yaz("tablo_filtre_senaryo.tex", tablo_ortami(
        "tab:filtresenaryo", "Senaryolara göre filtre etkisi: ortalama IoU farkı (filtre $-$ yok)",
        "llrrrrrr", ["Tracker", "Filtre", "S1", "S2", "S3", "S4", "S5", "Tümü"], satirlar[:-1], sigdir=True))

    # 9) Filtre parametreleri ve 640x480 süreleri
    sure = v["filtre_sure"].set_index("filtre")["ms_kare_640x480"]
    satirlar = [
        f"Gauss & Alçak geçiren & ${on_isleme.GAUSS_CEKIRDEK[0]}\\times{on_isleme.GAUSS_CEKIRDEK[1]}$, "
        f"$\\sigma={sayi(on_isleme.GAUSS_SIGMA, 1)}$ & {sayi(sure['gauss'], 2)}",
        f"Medyan & Doğrusal olmayan, AG & ${on_isleme.MEDYAN_PENCERE}\\times{on_isleme.MEDYAN_PENCERE}$ & {sayi(sure['medyan'], 2)}",
        f"Bilateral & Kenar koruyan & $d={on_isleme.BILATERAL_CAP}$, $\\sigma_r=\\sigma_s={on_isleme.BILATERAL_SIGMA_RENK}$ & {sayi(sure['bilateral'], 2)}",
        f"Keskinleştirme & Yüksek frekans vurgusu & $k={sayi(on_isleme.KESKINLESTIRME_K, 1)}$ & {sayi(sure['keskinlestirme'], 2)}",
        f"CLAHE & Yerel kontrast & clip $={sayi(on_isleme.CLAHE_KIRPMA, 1)}$, ${on_isleme.CLAHE_IZGARA[0]}\\times{on_isleme.CLAHE_IZGARA[1]}$ & {sayi(sure['clahe'], 2)}",
    ]
    tablo_yaz("tablo_filtre_param.tex", tablo_ortami(
        "tab:filtreparam", "Ön işleme filtreleri, parametreleri ve $640\\times480$ karede tek başına "
        "ölçülen süre (ms/kare; AG: alçak geçiren)", "llll", ["Filtre", "Tür", "Parametre", "ms"], satirlar))

    # 10) Parametre taraması
    satirlar = []
    yok_ozet = tumu[tumu["filtre"] == "yok"].set_index("tracker")
    satirlar.append(" & ".join(["Yok", sayi(yok_ozet.loc["CSRT", "ortalama_iou"]), "--", "--",
                                sayi(yok_ozet.loc["CSRT", "kayma_yuzdesi"], 2),
                                sayi(yok_ozet.loc["KCF", "ortalama_iou"]), "--", "--"]))
    for filtre, ad, degerler in (("gauss", "Gauss $\\sigma$", (0.5, 1.0, 2.0)), ("clahe", "CLAHE clip", (1.0, 2.0, 4.0))):
        for p in degerler:
            hucre = [f"{ad} $={sayi(p, 1)}$"]
            for tracker in ("CSRT", "KCF"):
                g = t_fark[(t_fark["filtre"] == filtre) & (t_fark["parametre"] == p) & (t_fark["tracker"] == tracker)]
                hucre += [sayi(g["ortalama_iou"].mean()), sayi(g["fark"].mean(), 3, True),
                          f"{(g['fark'] > 0.02).sum()} / {(g['fark'] < -0.02).sum()}"]
                if tracker == "CSRT":
                    hucre.append(sayi(g["kayma_yuzdesi"].mean(), 2))
            satirlar.append(" & ".join(hucre))
    tablo_yaz("tablo_tarama.tex", tablo_ortami(
        "tab:tarama", "Parametre taraması (Kalman kapalı, tüm videolar). İyi/kötü: IoU farkı $>+0{,}02$ / "
        "$<-0{,}02$ olan video sayısı", "lrrrrrrr",
        ["Ayar", "CSRT IoU", "Fark", "İyi/Kötü", "Kayma\\%", "KCF IoU", "Fark", "İyi/Kötü"], satirlar,
        genis=True))

    # 11) Ek: veri seti listesi (tek sütun düzeninde longtable)
    satirlar = []
    for r in liste.itertuples():
        satirlar.append(" & ".join([latex_kacis(os.path.splitext(r.video)[0]), KAYNAK_ADI[r.kaynak_turu],
                                    latex_kacis(r.kaynak if r.kaynak_turu == "OTB" else "--").replace("OTB (", "").rstrip(")"),
                                    r.cozunurluk.replace("x", "$\\times$"), sayi(r.fps, 1), sayi(r.sure_s, 2),
                                    tam(r.kare_sayisi), tam(r.gt_araligi)]) + " \\\\")
    ek_veri_baslik = kalin_satir(["Video", "Kaynak", "OTB dizisi ve nitelikleri", "Çözünürlük", "FPS",
                                  "Süre (s)", "Kare", "GT aralığı"]) + " \\\\ \\midrule"
    tablo_yaz("tablo_ek_veri.tex", "\n".join([
        "\\begin{longtable}{llp{5.0cm}lrrrr}",
        "\\caption{Veri setindeki videolar (OTB nitelikleri: IV aydınlatma, SV ölçek, OCC kapanma, "
        "DEF şekil bozulması, MB bulanıklık, FM hızlı hareket, IPR/OPR dönme, OV kadraj dışı, "
        "BC karmaşık arka plan, LR düşük çözünürlük)}\\label{tab:ekveri}\\\\",
        "\\toprule " + ek_veri_baslik, "\\endfirsthead",
        "\\toprule " + ek_veri_baslik, "\\endhead", "\\bottomrule", "\\endfoot"] + satirlar + ["\\end{longtable}"]))

    # 12) Ek: video bazında ana deney sonuçları
    satirlar = []
    for video in liste["video"]:
        for yontem in YONTEMLER:
            s = ana[(ana["video"] == video) & (ana["yontem"] == yontem)].iloc[0]
            satirlar.append(" & ".join([latex_kacis(os.path.splitext(video)[0]) if yontem == "CSRT" else "",
                                        yontem, sayi(s["ortalama_iou"]), sayi(s["basari_orani"]),
                                        sayi(s["hassasiyet"]), sayi(s["ortalama_merkez_hatasi"], 1),
                                        sayi(s["track_loss_yuzdesi"], 1), sayi(s["kayma_yuzdesi"], 1),
                                        tam(s["yanlis_takip_sayisi"]), tam(s["kayip_olay_sayisi"]),
                                        tam(s["yeniden_tespit_sayisi"]), sayi(s["fps_islem"], 1)]) + " \\\\")
        satirlar.append("\\midrule")
    baslik = kalin_satir(["Video", "Yöntem", "IoU", "Başarı", "Hass.", "Merkez", "Kayıp\\%",
                          "Kayma\\%", "Yanlış", "Olay", "Y.\\,tespit", "kare/s"]) + " \\\\ \\midrule"
    tablo_yaz("tablo_ek_video.tex", "\n".join([
        "\\begin{longtable}{llrrrrrrrrrr}",
        "\\caption{Ana deney: video ve yöntem bazında sonuçlar (Merkez: ortalama merkez hatası, px; "
        "Olay: kayıp olayı sayısı; Y.\\,tespit: yeniden tespit sayısı)}\\label{tab:ekvideo}\\\\",
        "\\toprule " + baslik, "\\endfirsthead", "\\toprule " + baslik, "\\endhead",
        "\\bottomrule", "\\endfoot"] + satirlar[:-1] + ["\\end{longtable}"]))

    # 13) Ek: filtre deneyinde video bazında IoU farkı (CSRT ve KCF)
    satirlar = []
    for video in liste["video"]:
        hucre = [latex_kacis(os.path.splitext(video)[0])]
        for tracker in ("CSRT", "KCF"):
            g = f_fark[(f_fark["video"] == video) & (f_fark["tracker"] == tracker)].set_index("filtre")
            hucre.append(sayi(g.loc["yok", "ortalama_iou"]))
            hucre += [sayi(g.loc[f, "fark"], 2, True) for f in on_isleme.FILTRELER[1:]]
        satirlar.append(" & ".join(hucre) + " \\\\")
    kisa = ["G", "M", "B", "K", "C"]
    baslik = (kalin_satir(["Video", "\\multicolumn{6}{c}{CSRT}", "\\multicolumn{6}{c}{KCF}"])
              + " \\\\ & " + kalin_satir(["yok IoU"] + kisa + ["yok IoU"] + kisa) + " \\\\ \\midrule")
    tablo_yaz("tablo_ek_filtre.tex", "\n".join([
        "\\begin{longtable}{lrrrrrrrrrrrr}",
        "\\caption{Filtre deneyi: video bazında IoU farkı (filtre $-$ yok). G: Gauss, M: medyan, "
        "B: bilateral, K: keskinleştirme, C: CLAHE}\\label{tab:ekfiltre}\\\\",
        "\\toprule " + baslik, "\\endfirsthead", "\\toprule " + baslik, "\\endhead",
        "\\bottomrule", "\\endfoot"] + satirlar + ["\\end{longtable}"]))


# ---------------------------------------------------------------------------
# Şekiller
# ---------------------------------------------------------------------------

def sekiller_uret():
    g = os.path.join(CIKTI, "grafikler")
    fg = os.path.join(CIKTI, "filtre_gorselleri")
    fd = os.path.join(CIKTI, "filtre_deneyi", "grafikler")
    pt = os.path.join(CIKTI, "parametre_taramasi", "grafikler")
    ok = os.path.join(CIKTI, "ornek_kareler")

    sekil_kopyala(os.path.join("rapor", "gorseller", "gui_ekran.png"), "gui_ekran.png")
    sekil_yaz("sekil_gui.tex", "gui_ekran.png",
              "Tkinter arayüzü: solda video ve rota, sağda takip bilgileri ve ön işleme seçimi",
              "fig:gui", genislik="0.85\\textwidth")

    for kaynak, hedef, baslik, etiket, genis in [
        (os.path.join(g, "karsilastirma_ortalama_iou.png"), "karsilastirma_iou.png",
         "Senaryolara göre ortalama IoU", "fig:karsiou", False),
        (os.path.join(g, "karsilastirma_track_loss_yuzdesi.png"), "karsilastirma_loss.png",
         "Senaryolara göre track-loss yüzdesi", "fig:karsloss", False),
        (os.path.join(g, "karsilastirma_kayma_yuzdesi.png"), "karsilastirma_kayma.png",
         "Senaryolara göre kayma yüzdesi (takip OK, IoU $<0{,}2$)", "fig:karskayma", False),
        (os.path.join(g, "karsilastirma_fps_islem.png"), "karsilastirma_fps.png",
         "Senaryolara göre işlem hızı", "fig:karsfps", False),
        (os.path.join(g, "kcf_esik_deneyi.png"), "kcf_esik.png",
         "KCF kayıp eşiğinin IoU, track-loss, yanlış takip ve kayma üzerindeki etkisi", "fig:kcfesik", True),
        (os.path.join(fg, "cekirdekler.png"), "cekirdekler.png",
         "Gauss ($5\\times5$, $\\sigma=1$) ve unsharp mask ($k=1$) çekirdekleri ve frekans yanıtlarının "
         "$f_y=0$ kesiti", "fig:cekirdek", True),
        (os.path.join(fg, "spektrum_orani.png"), "spektrum_orani.png",
         "Filtrelerin deneysel frekans yanıtı: radyal ortalamalı $|F_{\\text{sonra}}|/|F_{\\text{önce}}|$ "
         "oranı ($<1$ bastırma, $>1$ vurgu)", "fig:spektrum", True),
        (os.path.join(fg, "gauss_ornekler.png"), "gauss_ornekler.png",
         "Gauss filtresi (alçak geçiren): üç örnek karede önce/sonra ve log genlik spektrumu (aynı renk ölçeği)",
         "fig:gaussornek", True),
        (os.path.join(fg, "keskinlestirme_ornekler.png"), "keskin_ornekler.png",
         "Keskinleştirme (yüksek frekans vurgusu): önce/sonra ve log genlik spektrumu", "fig:keskinornek", True),
        (os.path.join(fg, "tum_filtreler_karanlik.png"), "tum_filtreler_karanlik.png",
         "Karanlık OTB karesi (CarDark) üzerinde tüm ön işleme filtreleri", "fig:tumkaranlik", True),
        (os.path.join(fd, "iou_farki_CSRT.png"), "iou_farki_csrt.png",
         "CSRT: filtresize göre IoU değişimi (senaryolara göre)", "fig:farkcsrt", False),
        (os.path.join(fd, "iou_farki_KCF.png"), "iou_farki_kcf.png",
         "KCF: filtresize göre IoU değişimi (senaryolara göre)", "fig:farkkcf", False),
        (os.path.join(fd, "hiz_maliyeti.png"), "hiz_maliyeti.png",
         "Filtrelerin işlem süresi maliyeti: solda $640\\times480$ karede filtre süresi, sağda filtre+takip hızı",
         "fig:hizmaliyet", True),
        (os.path.join(pt, "iou_parametre.png"), "iou_parametre.png",
         "Parametre taraması: Gauss $\\sigma$ ve CLAHE kırpma sınırına göre ortalama IoU (kesikli: filtresiz)",
         "fig:tarama", True),
    ]:
        sekil_kopyala(kaynak, hedef)
        sekil_yaz(f"sekil_{os.path.splitext(hedef)[0]}.tex", hedef, baslik, etiket,
                  genislik="\\textwidth" if genis else "0.72\\textwidth")

    # Başarı ve hassasiyet eğrileri yan yana (geniş şekil)
    sekil_kopyala(os.path.join(g, "basari_egrisi.png"), "basari_egrisi.png")
    sekil_kopyala(os.path.join(g, "hassasiyet_egrisi.png"), "hassasiyet_egrisi.png")
    tablo_yaz("sekil_egriler.tex", "\n".join([
        "\\begin{figure}[!htbp]", "\\centering",
        alt_sekil("basari_egrisi.png", "Başarı eğrisi (AUC ile)"), "\\hfill",
        alt_sekil("hassasiyet_egrisi.png", "Hassasiyet eğrisi (kesikli çizgi: 20 px)"),
        "\\caption{Tüm videolar üzerinden başarı ve hassasiyet eğrileri}",
        "\\label{fig:egriler}", "\\end{figure}"]))

    # Senaryo başına başarılı / başarısız örnek kareler: (a) başarılı, (b) başarısız
    for kod in ["S1", "S2", "S3", "S4", "S5"]:
        sekil_kopyala(os.path.join(ok, f"{kod}_basarili.png"), f"{kod}_basarili.png")
        sekil_kopyala(os.path.join(ok, f"{kod}_basarisiz.png"), f"{kod}_basarisiz.png")
        tablo_yaz(f"sekil_ornek_{kod}.tex", "\n".join([
            "\\begin{figure}[!htbp]", "\\centering",
            alt_sekil(f"{kod}_basarili.png",
                      f"Başarılı: \\deger{{ornek/{kod}/iyivideo}}, \\deger{{ornek/{kod}/iyiyontem}}, "
                      f"kare \\deger{{ornek/{kod}/iyikare}}"),
            "\\hfill",
            alt_sekil(f"{kod}_basarisiz.png",
                      f"Başarısız: \\deger{{ornek/{kod}/kotuvideo}}, \\deger{{ornek/{kod}/kotuyontem}}, "
                      f"kare \\deger{{ornek/{kod}/kotukare}} (\\deger{{ornek/{kod}/kotutur}})"),
            f"\\caption{{{kod}: başarılı ve başarısız örnek kareler. Yeşil: GT, kırmızı: takip}}",
            f"\\label{{fig:ornek{kod}}}", "\\end{figure}"]))


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    os.makedirs(URETILEN, exist_ok=True)
    os.makedirs(SEKILLER, exist_ok=True)

    v = verileri_oku()
    kareler = kare_tablolari(v["ana"])

    d = DegerYazici()
    kod_sabitleri(d)
    veri_seti_degerleri(d, v)
    ana_degerleri(d, v, kareler)
    esik_degerleri(d, v)
    f_fark = filtre_degerleri(d, v)
    ok_tablo = ok_kare_iou(v)
    for (tracker, filtre), g in ok_tablo.groupby(["tracker", "filtre"]):
        d.ekle(f"filtre/{tracker}/{filtre}/okiou", sayi(g["ok_iou"].mean(), 3))
        d.ekle(f"filtre/{tracker}/{filtre}/okkotulesen", tam((g["fark"] < -0.02).sum()))
    t_fark = tarama_degerleri(d, v)
    hiz_tekrari(d, v)
    secimler = ornek_degerleri(d, v, kareler)
    cozumlu_ornek_degerleri(d, secimler["S1"])
    d.yaz(os.path.join(URETILEN, "degerler.tex"))

    tablolar_uret(v, f_fark, ok_tablo, t_fark)
    sekiller_uret()
    print(f"Üretildi: {len(d.satirlar)} değer, tablolar ve şekiller -> {LATEX_KLASORU}")


if __name__ == "__main__":
    main()
