"""dogrulama.py için birim testleri (IoU, merkez hatası, değerlendirme kuralları)."""

import pytest

import dogrulama


def test_iou_ayni_kutu_1_olmali():
    assert dogrulama.iou((10, 20, 30, 40), (10, 20, 30, 40)) == 1.0


def test_iou_ayrik_kutular_0_olmali():
    assert dogrulama.iou((0, 0, 10, 10), (50, 50, 10, 10)) == 0.0


def test_iou_bilinen_kismi_ortusme():
    # Kesişim 5x10 = 50, birleşim 100 + 100 - 50 = 150  ->  1/3
    assert dogrulama.iou((0, 0, 10, 10), (5, 0, 10, 10)) == pytest.approx(1 / 3)


def test_iou_kenardan_degen_kutular_0_olmali():
    assert dogrulama.iou((0, 0, 10, 10), (10, 0, 10, 10)) == 0.0


def test_merkez_hatasi_3_4_5_ucgeni():
    assert dogrulama.merkez_hatasi((0, 0, 10, 10), (3, 4, 10, 10)) == pytest.approx(5.0)


def test_merkez_hatasi_ayni_merkez_farkli_boyut():
    # Merkezleri aynı (5, 5) olan iki kutu
    assert dogrulama.merkez_hatasi((0, 0, 10, 10), (2, 2, 6, 6)) == pytest.approx(0.0)


def dosya_yaz(yol, metin):
    """Test için küçük bir CSV dosyası yazar."""
    yol.write_text(metin, encoding="utf-8")
    return str(yol)


def test_degerlendir_kurallari(tmp_path):
    """Dört durumun (eşleşme, kayıp, doğru kayıp, yanlış takip) doğru sayıldığını denetler."""
    takip = dosya_yaz(tmp_path / "takip.csv", (
        "frame,time_s,x,y,w,h,cx,cy,speed_px_s,status\n"
        "0,0.0,0,0,10,10,5.0,5.0,,OK\n"        # GT var + OK, birebir aynı  -> IoU 1
        "1,0.1,,,,,,,,LOST\n"                  # GT var + LOST             -> IoU 0
        "2,0.2,,,,,,,,LOST\n"                  # GT boş + LOST             -> hesaba girmez
        "3,0.3,0,0,10,10,5.0,5.0,,OK\n"        # GT boş + OK               -> yanlış takip
    ))
    gt = dosya_yaz(tmp_path / "gt.csv", (
        "frame,x,y,w,h\n"
        "0,0,0,10,10\n"
        "1,0,0,10,10\n"
        "2,,,,\n"
        "3,,,,\n"
    ))

    sonuc = dogrulama.degerlendir(takip, gt, fps_islem=50.0)

    assert sonuc["ortalama_iou"] == pytest.approx(0.5)            # (1 + 0) / 2
    assert sonuc["ortalama_merkez_hatasi"] == pytest.approx(0.0)  # yalnızca eşleşen kare
    assert sonuc["basari_orani"] == pytest.approx(0.5)
    assert sonuc["hassasiyet"] == pytest.approx(0.5)
    assert sonuc["track_loss_yuzdesi"] == pytest.approx(50.0)     # 4 karenin 2'si LOST
    assert sonuc["yanlis_takip_sayisi"] == 1
    assert sonuc["fps_islem"] == 50.0


def test_degerlendir_seyrek_gt(tmp_path):
    """GT her karede olmak zorunda değildir; yalnızca GT'li kareler değerlendirilir."""
    takip = dosya_yaz(tmp_path / "takip.csv", (
        "frame,time_s,x,y,w,h,cx,cy,speed_px_s,status\n"
        "0,0.0,0,0,10,10,5.0,5.0,,OK\n"
        "1,0.1,50,50,10,10,55.0,55.0,,OK\n"    # GT yok: değerlendirmeye girmez
        "2,0.2,0,0,10,10,5.0,5.0,,OK\n"
    ))
    gt = dosya_yaz(tmp_path / "gt.csv", "frame,x,y,w,h\n0,0,0,10,10\n2,0,0,10,10\n")

    sonuc = dogrulama.degerlendir(takip, gt)
    assert sonuc["ortalama_iou"] == pytest.approx(1.0)
    assert sonuc["yanlis_takip_sayisi"] == 0


def test_basari_egrisi_auc():
    # Karelerin yarısı kusursuz (IoU 1), yarısı kayıp (IoU 0)
    esikler, oranlar, auc = dogrulama.basari_egrisi([1.0, 1.0, 0.0, 0.0])
    assert oranlar[0] == pytest.approx(0.5)      # eşik 0: yalnızca IoU > 0 olanlar
    assert oranlar[-1] == pytest.approx(0.0)     # eşik 1: IoU > 1 olan yok
    assert auc == pytest.approx(0.5, abs=0.01)


def test_hassasiyet_egrisi_kayip_kareler_basarisiz():
    esikler, oranlar = dogrulama.hassasiyet_egrisi([0.0, 10.0, float("inf"), float("inf")])
    assert oranlar[5] == pytest.approx(0.25)     # 5 px eşiğinde yalnızca ilk kare
    assert oranlar[20] == pytest.approx(0.5)     # kayıp kareler hiçbir eşikte başarılı olmaz
    assert oranlar[50] == pytest.approx(0.5)


def test_kayma_sessiz_basarisizlik(tmp_path):
    """Tracker 'OK' derken yerinde kalıyor, hedef ise uzaklaşıyor (sessiz başarısızlık).

    Hedef her karede 10 px sağa gider; tracker kutusu hiç kıpırdamaz.
    Kutular 10x10 olduğundan IoU sırasıyla 1, 0, 0, 0 olur:
    ilk kare eşleşme, sonraki 3 kare kayma sayılmalı.
    """
    takip_satirlari = ["frame,time_s,x,y,w,h,cx,cy,speed_px_s,status"]
    gt_satirlari = ["frame,x,y,w,h"]
    for kare in range(4):
        takip_satirlari.append(f"{kare},{kare / 10},0,0,10,10,5.0,5.0,,OK")
        gt_satirlari.append(f"{kare},{10 * kare},0,10,10")
    takip = dosya_yaz(tmp_path / "takip.csv", "\n".join(takip_satirlari) + "\n")
    gt = dosya_yaz(tmp_path / "gt.csv", "\n".join(gt_satirlari) + "\n")

    kareler = dogrulama.kare_karsilastir(takip, gt)
    assert list(kareler["durum"]) == ["eslesme", "kayma", "kayma", "kayma"]

    sonuc = dogrulama.degerlendir(takip, gt)
    assert sonuc["kayma_yuzdesi"] == pytest.approx(75.0)      # 4 GT'li karenin 3'ü
    assert sonuc["track_loss_yuzdesi"] == pytest.approx(0.0)  # tracker hiç kayıp demedi
    assert sonuc["yanlis_takip_sayisi"] == 0                  # GT hiç boş değil
    # Eski metrik tanımları değişmedi: kayma kareleri GT var + OK olarak sayılır
    assert sonuc["ortalama_iou"] == pytest.approx(0.25)
    assert sonuc["basari_orani"] == pytest.approx(0.25)
    assert sonuc["ortalama_merkez_hatasi"] == pytest.approx((0 + 10 + 20 + 30) / 4)
    assert sonuc["hassasiyet"] == pytest.approx(0.75)         # 0, 10, 20 px <= 20


def test_kayma_esigi_siniri(tmp_path):
    """Eşiğin hemen üstündeki IoU (0.25) eşleşme, hemen altındaki (0.18) kayma sayılır."""
    # 10x10 kutular, 10x(x) kaydırma: kesişim 10*(10-d), birleşim 10*(10+d)
    # IoU = (10-d)/(10+d) = 0.2 -> d = 6.666...; d = 6 için IoU = 0.25 (eşleşme),
    # d = 7 için IoU = 0.176 (kayma)
    takip = dosya_yaz(tmp_path / "takip.csv", (
        "frame,time_s,x,y,w,h,cx,cy,speed_px_s,status\n"
        "0,0.0,0,0,10,10,5.0,5.0,,OK\n"
        "1,0.1,0,0,10,10,5.0,5.0,,OK\n"
    ))
    gt = dosya_yaz(tmp_path / "gt.csv", "frame,x,y,w,h\n0,6,0,10,10\n1,7,0,10,10\n")
    kareler = dogrulama.kare_karsilastir(takip, gt)
    assert list(kareler["durum"]) == ["eslesme", "kayma"]


def test_kayma_kesintisiz_iyi_takipte_sifir(tmp_path):
    takip = dosya_yaz(tmp_path / "takip.csv", (
        "frame,time_s,x,y,w,h,cx,cy,speed_px_s,status\n"
        "0,0.0,0,0,10,10,5.0,5.0,,OK\n"
        "1,0.1,1,0,10,10,6.0,5.0,,OK\n"
    ))
    gt = dosya_yaz(tmp_path / "gt.csv", "frame,x,y,w,h\n0,0,0,10,10\n1,0,0,10,10\n")
    assert dogrulama.degerlendir(takip, gt)["kayma_yuzdesi"] == 0.0
