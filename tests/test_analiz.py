"""analiz.py için birim testleri (kayıt oluşturma, hız ve LOST kuralları, olaylar)."""

import pandas as pd
import pytest

import analiz


def kayitlari_uret(kutular, fps=30.0):
    """Kutu listesinden (None = kayıp) ardışık kayıtlar üretir."""
    kayitlar = []
    onceki = None
    for frame_no, kutu in enumerate(kutular):
        onceki = analiz.kayit_olustur(frame_no, fps, kutu, onceki)
        kayitlar.append(onceki)
    return kayitlar


def test_ilk_karede_hiz_bos():
    kayit = analiz.kayit_olustur(0, 30.0, (100, 50, 40, 80), None)
    assert kayit["status"] == "OK"
    assert kayit["time_s"] == 0.0
    assert kayit["cx"] == 120.0     # 100 + 40/2
    assert kayit["cy"] == 90.0      # 50 + 80/2
    assert kayit["speed_px_s"] is None


def test_hiz_hesabi():
    ilk = analiz.kayit_olustur(0, 30.0, (100, 50, 40, 80), None)
    ikinci = analiz.kayit_olustur(1, 30.0, (103, 54, 40, 80), ilk)
    # Merkez 3 px sağa, 4 px aşağı kaydı: mesafe 5 px, süre 1/30 s -> 150 px/s
    assert ikinci["speed_px_s"] == pytest.approx(150.0)
    assert ikinci["time_s"] == pytest.approx(1 / 30, abs=1e-4)


def test_lost_satirinda_sayisal_sutunlar_bos():
    ilk = analiz.kayit_olustur(0, 30.0, (100, 50, 40, 80), None)
    kayip = analiz.kayit_olustur(1, 30.0, None, ilk)
    assert kayip["status"] == "LOST"
    for sutun in ("x", "y", "w", "h", "cx", "cy", "speed_px_s"):
        assert kayip[sutun] is None
    # Kare numarası ve zaman her zaman doludur
    assert kayip["frame"] == 1
    assert kayip["time_s"] == pytest.approx(1 / 30, abs=1e-4)


def test_lost_sonrasi_ilk_ok_karede_hiz_bos():
    kayitlar = kayitlari_uret([(0, 0, 10, 10), None, (30, 0, 10, 10), (33, 4, 10, 10)])
    assert kayitlar[2]["status"] == "OK"
    assert kayitlar[2]["speed_px_s"] is None            # kayıptan sonraki ilk OK kare
    assert kayitlar[3]["speed_px_s"] == pytest.approx(150.0)


def test_kayit_10_sutunlu():
    kayit = analiz.kayit_olustur(0, 30.0, (1, 2, 3, 4), None)
    assert list(kayit.keys()) == analiz.SUTUNLAR
    assert len(analiz.SUTUNLAR) == 10


def test_kayip_olaylari():
    kayitlar = kayitlari_uret([(0, 0, 10, 10), (1, 0, 10, 10), None, None, (5, 0, 10, 10)])
    df = pd.DataFrame(kayitlar, columns=analiz.SUTUNLAR)

    olaylar = analiz.kayip_olaylari(df)

    assert len(olaylar) == 2
    assert olaylar[0]["frame"] == 2
    assert olaylar[0]["olay"] == "kayıp"
    assert olaylar[0]["aciklama"] == "OK->LOST"
    assert olaylar[0]["time_s"] == pytest.approx(2 / 30, abs=1e-4)
    assert olaylar[1]["frame"] == 4
    assert olaylar[1]["olay"] == "yeniden görünme"
    assert olaylar[1]["aciklama"] == "LOST->OK"


def test_kayip_olaylari_kesintisiz_takipte_bos():
    kayitlar = kayitlari_uret([(0, 0, 10, 10), (1, 0, 10, 10), (2, 0, 10, 10)])
    df = pd.DataFrame(kayitlar, columns=analiz.SUTUNLAR)
    assert analiz.kayip_olaylari(df) == []


def test_ozet_istatistik():
    # 0 -> 1: 3-4-5 üçgeni (5 px), 2. kare kayıp, 3 -> 4: 10 px
    kayitlar = kayitlari_uret([(0, 0, 10, 10), (3, 4, 10, 10), None,
                               (50, 0, 10, 10), (60, 0, 10, 10)], fps=10.0)
    df = pd.DataFrame(kayitlar, columns=analiz.SUTUNLAR)

    ozet = analiz.ozet_istatistik(df)

    assert ozet["toplam_kare"] == 5
    assert ozet["ok_kare"] == 4
    assert ozet["lost_kare"] == 1
    assert ozet["lost_yuzdesi"] == pytest.approx(20.0)
    assert ozet["kayip_olay_sayisi"] == 1
    assert ozet["toplam_yol_px"] == pytest.approx(15.0)     # 5 + 10 (kayıp arası sayılmaz)
    assert ozet["maks_hiz"] == pytest.approx(100.0)         # 10 px / 0.1 s
    assert ozet["ortalama_hiz"] == pytest.approx(75.0)      # (50 + 100) / 2
