"""tracker.py için birim testleri (tracker oluşturma ve kutu kırpma)."""

import pytest

import tracker


@pytest.mark.parametrize("ad", ["CSRT", "KCF", "csrt", "kcf"])
def test_tracker_olusturulabiliyor(ad):
    assert tracker.tracker_olustur(ad) is not None


def test_desteklenmeyen_tracker_hata_verir():
    with pytest.raises(ValueError):
        tracker.tracker_olustur("MOSSE")


def test_bbox_kare_icindeyse_degismez():
    assert tracker.bbox_sinirla((10, 20, 30, 40), 640, 480) == (10, 20, 30, 40)


def test_bbox_tasan_kisim_kirpilir():
    # Soldan 10 px ve üstten 5 px taşıyor
    assert tracker.bbox_sinirla((-10, -5, 50, 40), 640, 480) == (0, 0, 40, 35)
    # Sağ alttan taşıyor
    assert tracker.bbox_sinirla((600, 450, 100, 100), 640, 480) == (600, 450, 40, 30)


@pytest.mark.parametrize("bbox", [
    (10, 10, 0, 20),            # sıfır genişlik
    (10, 10, 20, -5),           # negatif yükseklik
    (700, 10, 20, 20),          # tamamen sağda dışarıda
    (-50, 10, 20, 20),          # tamamen solda dışarıda
    (10, 500, 20, 20),          # tamamen aşağıda dışarıda
    (float("nan"), 0, 10, 10),  # sayı değil
])
def test_gecersiz_bbox_none_doner(bbox):
    assert tracker.bbox_sinirla(bbox, 640, 480) is None
