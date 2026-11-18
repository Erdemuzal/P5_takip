"""on_isleme.py için birim testleri."""

import numpy as np
import pytest

import on_isleme


@pytest.fixture
def ornek_kare():
    """Rastgele dokulu küçük bir BGR kare."""
    rastgele = np.random.default_rng(0)
    return rastgele.integers(0, 256, (60, 80, 3), dtype=np.uint8)


@pytest.mark.parametrize("filtre", on_isleme.FILTRELER)
def test_boyut_ve_veri_tipi_korunur(ornek_kare, filtre):
    sonuc = on_isleme.on_isle(ornek_kare, filtre)
    assert sonuc.shape == ornek_kare.shape
    assert sonuc.dtype == np.uint8


def test_yok_birebir_ayni(ornek_kare):
    sonuc = on_isleme.on_isle(ornek_kare, "yok")
    assert np.array_equal(sonuc, ornek_kare)


@pytest.mark.parametrize("filtre", ["gauss", "medyan", "bilateral", "keskinlestirme", "clahe"])
def test_filtreler_kareyi_degistirir(ornek_kare, filtre):
    assert not np.array_equal(on_isleme.on_isle(ornek_kare, filtre), ornek_kare)


@pytest.mark.parametrize("filtre", on_isleme.FILTRELER)
def test_girdi_karesi_bozulmaz(ornek_kare, filtre):
    kopya = ornek_kare.copy()
    on_isleme.on_isle(ornek_kare, filtre)
    assert np.array_equal(ornek_kare, kopya)


def test_bilinmeyen_filtre_hata_verir(ornek_kare):
    with pytest.raises(ValueError):
        on_isleme.on_isle(ornek_kare, "laplace")


def test_gauss_gurultu_varyansini_azaltir():
    """Alçak geçiren filtre düz bir bölgedeki gürültüyü azaltmalı."""
    rastgele = np.random.default_rng(1)
    gurultulu = np.clip(128 + rastgele.normal(0, 20, (100, 100, 3)), 0, 255).astype(np.uint8)
    yumusak = on_isleme.on_isle(gurultulu, "gauss")
    assert yumusak.astype(float).std() < gurultulu.astype(float).std()


def test_keskinlestirme_kenar_kontrastini_artirir():
    """Yüksek frekans vurgusu bir basamak kenarındaki farkı büyütmeli."""
    kare = np.zeros((20, 20, 3), dtype=np.uint8)
    kare[:, 10:] = 100
    sonuc = on_isleme.on_isle(kare, "keskinlestirme").astype(int)
    # Kenarın hemen sağı daha parlak, hemen solu daha karanlık (en fazla 0) olmalı
    assert sonuc[10, 10, 0] > 100
    assert sonuc[10, 9, 0] <= 0 + 1


def test_parametre_varsayilanla_ayni(ornek_kare):
    """Taramadaki sigma = 1.0 ve clipLimit = 2.0, varsayılan ayarla birebir aynı olmalı."""
    assert np.array_equal(on_isleme.on_isle(ornek_kare, "gauss", 1.0),
                          on_isleme.on_isle(ornek_kare, "gauss"))
    assert np.array_equal(on_isleme.on_isle(ornek_kare, "clahe", 2.0),
                          on_isleme.on_isle(ornek_kare, "clahe"))


def test_gauss_cekirdek_boyutu_sigmadan_turetilir():
    assert [on_isleme.gauss_cekirdek_boyutu(s) for s in (0.5, 1.0, 2.0)] == [3, 5, 9]


def test_gauss_sigma_buyudukce_daha_cok_yumusatir():
    """Daha büyük sigma, gürültüyü daha çok bastırmalı (alçak geçiren kesim frekansı düşer)."""
    rastgele = np.random.default_rng(2)
    gurultulu = np.clip(128 + rastgele.normal(0, 20, (100, 100, 3)), 0, 255).astype(np.uint8)
    sapmalar = [on_isleme.on_isle(gurultulu, "gauss", s).astype(float).std() for s in (0.5, 1.0, 2.0)]
    assert sapmalar[0] > sapmalar[1] > sapmalar[2]
