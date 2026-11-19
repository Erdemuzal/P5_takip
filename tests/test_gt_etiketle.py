"""gt_etiketle.py yeniden etiketleme (--kare) için testler."""

import os

import cv2
import numpy as np
import pytest

import gt_etiketle

GT_METNI = (
    "frame,x,y,w,h\n"
    "0,10,20,30,40\n"
    "10,12,20,30,40\n"
    "20,,,,\n"
    "30,15,21,30,41\n"
)


@pytest.fixture
def gt_dosyasi(tmp_path):
    yol = tmp_path / "deneme_gt.csv"
    yol.write_bytes(GT_METNI.encode("utf-8"))
    return str(yol)


@pytest.fixture
def kucuk_video(tmp_path):
    """40 karelik küçük bir test videosu."""
    yol = str(tmp_path / "deneme.mp4")
    yazici = cv2.VideoWriter(yol, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (64, 48))
    for i in range(40):
        yazici.write(np.full((48, 64, 3), i * 5, dtype=np.uint8))
    yazici.release()
    return yol


def test_satir_metni():
    assert gt_etiketle.satir_metni(210, (0, 160, 63, 416)) == "210,0,160,63,416"
    assert gt_etiketle.satir_metni(220, None) == "220,,,,"


def test_yalnizca_duzenlenen_satirlar_degisir(gt_dosyasi):
    gt_etiketle.satirlari_degistir(gt_dosyasi, {10: (1, 2, 3, 4), 20: (5, 6, 7, 8), 30: None})

    eski = GT_METNI.split("\n")
    yeni = open(gt_dosyasi, encoding="utf-8").read().split("\n")
    assert len(yeni) == len(eski)
    farkli = [i for i, (a, b) in enumerate(zip(eski, yeni)) if a != b]
    assert farkli == [2, 3, 4]                 # yalnızca 10, 20, 30 numaralı karelerin satırları
    assert yeni[0] == "frame,x,y,w,h"          # başlık aynı
    assert yeni[1] == "0,10,20,30,40"          # dokunulmayan satır aynı
    assert yeni[2:5] == ["10,1,2,3,4", "20,5,6,7,8", "30,,,,"]


def test_satir_sonlari_korunur(tmp_path):
    yol = tmp_path / "crlf_gt.csv"
    yol.write_bytes(GT_METNI.replace("\n", "\r\n").encode("utf-8"))
    gt_etiketle.satirlari_degistir(str(yol), {20: (1, 1, 5, 5)})
    icerik = yol.read_bytes().decode("utf-8")
    assert icerik == GT_METNI.replace("20,,,,", "20,1,1,5,5").replace("\n", "\r\n")


def test_olmayan_kare_hata_verir_ve_dosyaya_dokunmaz(gt_dosyasi):
    with pytest.raises(ValueError):
        gt_etiketle.satirlari_degistir(gt_dosyasi, {15: (1, 2, 3, 4)})
    assert open(gt_dosyasi, encoding="utf-8").read() == GT_METNI


def test_yedek_alinir(gt_dosyasi, tmp_path):
    klasor = str(tmp_path / "yedekler")
    ilk = gt_etiketle.yedek_al(gt_dosyasi, klasor)
    ikinci = gt_etiketle.yedek_al(gt_dosyasi, klasor)   # aynı saniyede: üzerine yazmamalı
    assert ilk != ikinci
    assert open(ilk, encoding="utf-8").read() == GT_METNI
    assert open(ikinci, encoding="utf-8").read() == GT_METNI


def test_yeniden_etiketle_kararlar(gt_dosyasi, kucuk_video, tmp_path, monkeypatch):
    """Yeni kutu, boş ve 'koru' kararları yalnızca ilgili satırları değiştirmeli."""
    monkeypatch.setattr(gt_etiketle, "YEDEK_KLASORU", str(tmp_path / "yedekler"))
    monkeypatch.setattr(gt_etiketle.cv2, "destroyAllWindows", lambda: None)
    kararlar = {0: ("koru", None), 10: ("bos", None), 20: ("kutu", (3, 4, 20, 10))}
    gorulen_mevcut = {}

    def sahte_etiketle(kare, frame_no, toplam_kare, tamamlanan, toplam_etiket,
                       yeniden=False, mevcut=None):
        assert yeniden is True
        gorulen_mevcut[frame_no] = mevcut
        return kararlar[frame_no]

    monkeypatch.setattr(gt_etiketle, "kareyi_etiketle", sahte_etiketle)
    degisiklikler = gt_etiketle.yeniden_etiketle(kucuk_video, [0, 10, 20], gt_dosyasi)

    assert gorulen_mevcut == {0: (10, 20, 30, 40), 10: (12, 20, 30, 40), 20: None}
    assert degisiklikler == {10: None, 20: (3, 4, 20, 10)}
    assert open(gt_dosyasi, encoding="utf-8").read() == (
        "frame,x,y,w,h\n"
        "0,10,20,30,40\n"
        "10,,,,\n"
        "20,3,4,20,10\n"
        "30,15,21,30,41\n"
    )
    assert len(os.listdir(tmp_path / "yedekler")) == 1


def test_yeniden_etiketle_degisiklik_yoksa_yazmaz(gt_dosyasi, kucuk_video, tmp_path, monkeypatch):
    monkeypatch.setattr(gt_etiketle, "YEDEK_KLASORU", str(tmp_path / "yedekler"))
    monkeypatch.setattr(gt_etiketle.cv2, "destroyAllWindows", lambda: None)
    monkeypatch.setattr(gt_etiketle, "kareyi_etiketle", lambda *a, **k: ("koru", None))

    assert gt_etiketle.yeniden_etiketle(kucuk_video, [0, 30], gt_dosyasi) == {}
    assert open(gt_dosyasi, encoding="utf-8").read() == GT_METNI
    assert not os.path.exists(tmp_path / "yedekler")


def test_yeniden_etiketle_olmayan_kare_hatasi(gt_dosyasi, kucuk_video):
    with pytest.raises(ValueError, match="etiketli değil"):
        gt_etiketle.yeniden_etiketle(kucuk_video, [10, 15], gt_dosyasi)
    assert open(gt_dosyasi, encoding="utf-8").read() == GT_METNI


def test_yeniden_etiketle_gt_dosyasi_yoksa_hata(kucuk_video, tmp_path):
    with pytest.raises(FileNotFoundError):
        gt_etiketle.yeniden_etiketle(kucuk_video, [0], str(tmp_path / "yok_gt.csv"))
