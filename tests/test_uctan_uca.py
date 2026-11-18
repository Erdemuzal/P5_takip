"""Uçtan uca test: sentetik bir video üret, takip et, GT ile karşılaştır."""

import os

import pytest

import deney_calistir
import dogrulama
import rapor
import sentetik_video
import veri_seti_listesi
from takip_oturumu import videoyu_isle


@pytest.fixture
def sentetik_videolar(tmp_path, monkeypatch):
    """Sentetik videoları geçici bir klasöre üretir (proje klasörüne dokunmaz)."""
    monkeypatch.setattr(sentetik_video, "VIDEO_KLASORU", str(tmp_path / "videolar"))
    monkeypatch.setattr(sentetik_video, "GT_KLASORU", str(tmp_path / "ground_truth"))
    # Test sırasında gerçek kaynak haritası değişmesin
    monkeypatch.setattr(veri_seti_listesi, "kaynak_kaydet", lambda video_adi, kaynak: None)

    sentetik_video.video_uret("S1_test", sentetik_video.s1_normal, cesit=1, tohum=1)
    sentetik_video.video_uret("S4_test", sentetik_video.s4_cikis, cesit=1, tohum=2)
    # cesit=2: hedef çıktığı yerden farklı bir yerden geri girer
    sentetik_video.video_uret("S4_test2", sentetik_video.s4_cikis, cesit=2, tohum=3)
    return tmp_path


def takip_et_ve_degerlendir(klasor, ad, tracker_adi, kalman_acik=False):
    """Videoyu takip eder, CSV'yi kaydeder; (metrikler, oturum) döndürür."""
    video_yolu = os.path.join(str(klasor), "videolar", ad + ".mp4")
    gt_yolu = os.path.join(str(klasor), "ground_truth", ad + "_gt.csv")
    baslangic, bbox = deney_calistir.ilk_gt_kutusu(gt_yolu)

    oturum, _ = videoyu_isle(video_yolu, bbox, tracker_adi=tracker_adi,
                             kalman_acik=kalman_acik, baslangic_karesi=baslangic)
    takip_yolu = os.path.join(str(klasor), f"{ad}_{tracker_adi}.csv")
    rapor.csv_kaydet(oturum.kayitlar, takip_yolu)
    return dogrulama.degerlendir(takip_yolu, gt_yolu), oturum


@pytest.mark.parametrize("tracker_adi", ["CSRT", "KCF"])
def test_normal_harekette_ortalama_iou_makul(sentetik_videolar, tracker_adi):
    metrikler, oturum = takip_et_ve_degerlendir(sentetik_videolar, "S1_test", tracker_adi)

    assert len(oturum.kayitlar) == sentetik_video.KARE_SAYISI   # her kare için bir satır
    assert metrikler["ortalama_iou"] > 0.6
    assert metrikler["basari_orani"] > 0.8
    assert metrikler["track_loss_yuzdesi"] < 10


def test_kadrajdan_cikinca_kayip_bildirilir(sentetik_videolar):
    metrikler, oturum = takip_et_ve_degerlendir(sentetik_videolar, "S4_test", "KCF")

    olaylar = oturum.tum_olaylar()
    assert any(olay["olay"] == "kayıp" for olay in olaylar)
    assert metrikler["track_loss_yuzdesi"] > 5


def test_kalman_ile_yeniden_tespit(sentetik_videolar):
    """Kalman açıkken hedef geri döndüğünde şablon eşleşmesiyle yeniden bulunmalı.

    Hedef farklı bir yerden geri girdiği için tracker onu kendi başına bulamaz;
    yeniden tespit gerekir.
    """
    metrikler, oturum = takip_et_ve_degerlendir(sentetik_videolar, "S4_test2", "KCF",
                                                kalman_acik=True)

    olaylar = oturum.tum_olaylar()
    assert any(olay["olay"] == "yeniden tespit" for olay in olaylar)
    # Yeniden tespit karesi CSV'de LOST olarak kalmalı (dürüst ölçüm)
    tespit_karesi = next(olay["frame"] for olay in olaylar if olay["olay"] == "yeniden tespit")
    kayit = next(k for k in oturum.kayitlar if k["frame"] == tespit_karesi)
    assert kayit["status"] == "LOST"
    # Son karede takip yeniden başarılı olmalı
    assert oturum.kayitlar[-1]["status"] == "OK"


@pytest.mark.parametrize("filtre", ["gauss", "keskinlestirme"])
def test_on_isleme_filtresiyle_takip(sentetik_videolar, filtre):
    """Varsayılan olmayan bir ön işleme filtresiyle de takip uçtan uca çalışmalı."""
    video_yolu = os.path.join(str(sentetik_videolar), "videolar", "S1_test.mp4")
    gt_yolu = os.path.join(str(sentetik_videolar), "ground_truth", "S1_test_gt.csv")
    baslangic, bbox = deney_calistir.ilk_gt_kutusu(gt_yolu)

    islenmis_video = os.path.join(str(sentetik_videolar), f"S1_test_{filtre}.mp4")
    oturum, _ = videoyu_isle(video_yolu, bbox, tracker_adi="CSRT", baslangic_karesi=baslangic,
                             islenmis_video_yolu=islenmis_video, on_isleme_filtresi=filtre)
    takip_yolu = os.path.join(str(sentetik_videolar), f"S1_test_{filtre}.csv")
    rapor.csv_kaydet(oturum.kayitlar, takip_yolu)
    metrikler = dogrulama.degerlendir(takip_yolu, gt_yolu)

    assert oturum.on_isleme_filtresi == filtre
    assert len(oturum.kayitlar) == sentetik_video.KARE_SAYISI
    assert metrikler["ortalama_iou"] > 0.6
    assert oturum.filtre_ms_kare() > 0          # filtre süresi ayrıca ölçülmüş olmalı
    assert os.path.exists(islenmis_video)


def test_bilinmeyen_filtreyle_oturum_hata_verir():
    from takip_oturumu import TakipOturumu
    with pytest.raises(ValueError):
        TakipOturumu(30.0, "CSRT", on_isleme_filtresi="laplace")
