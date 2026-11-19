# Ground-truth düzeltme kaydı

Bu dosya, elle çizilen ground-truth (GT) etiketlerinde sonradan yapılan
düzeltmeleri kayıt altına alır.

## Kendi çekimlerimiz: S4_cikis_06 ve S4_cikis_07

`ground_truth/S4_cikis_06_gt.csv` ve `ground_truth/S4_cikis_07_gt.csv`
dosyalarındaki etiketlerin tamamı `gt_etiketle.py` aracıyla, her 10 karede
bir, **elle çizilmiştir**. Etiketler çizildikten sonra her etiketli kare
kutusuyla birlikte görsel olarak gözden geçirildi (genel bakış ızgarası ve
kenar bölgelerinin tam çözünürlükte büyütülmüş görüntüleri). Bu inceleme
sonucunda aşağıdaki **3 satır düzeltildi**; diğer tüm satırlar, satır
sırası ve dosya biçimi değiştirilmedi (düzeltme öncesi dosyalarla satır
satır karşılaştırılarak doğrulandı).

Değerler `x,y,w,h` biçimindedir (piksel; x, y sol üst köşe). Boş değer,
hedefin o karede görünmediği anlamına gelir.

| Video | Kare (zaman) | Eski değer | Yeni değer | Neden |
|---|---|---|---|---|
| S4_cikis_06 | 210 (7.00 s) | `1,144,121,432` | `0,160,63,416` | Kişi sol kenardan çıkıyor; görünen kısım yalnızca x = 0-62 aralığında. Eski kutu sağdaki duvarı da kapsıyordu. Yeni kutu yalnızca görünen kısmı içerir: üst sınır başın tepesi (y = 160), alt kenara kadar uzanır (gövde kadrajın altında devam ediyor). |
| S4_cikis_07 | 210 (7.00 s) | boş | `806,360,26,104` | Kişi sağ kenardan çıkmış olsa da çantanın / kolun bir parçası sağ alt köşede görünüyor (x = 806-831, y = 360-463). Diğer kenar karelerinde (ör. 06/240, 07/320, 07/430) olduğu gibi görünen parçaya kutu verildi. |
| S4_cikis_07 | 550 (18.33 s) | boş | `0,312,78,105` | Hedef sol kenardan yeniden giriyor; paltonun bir kısmı açıkça görünüyor (x = 0-77, y = 312-416). Paltonun altında zemin göründüğü için kutu alt kenara uzatılmadı. |

Notlar:

- Sınırlar, karelerin tam çözünürlükte büyütülmüş görüntüsü ve koyu piksel
  (kişi) ile açık arka plan (duvar / zemin) arasındaki parlaklık geçişi
  kullanılarak belirlendi.
- S4_cikis_06 kare 210 için ilk incelemede görünen genişlik "yaklaşık 50
  piksel" olarak tahmin edilmişti; tam çözünürlükte ölçüm, gömleğin
  x = 62'ye kadar uzandığını gösterdi (63 piksel genişlik).
- Düzeltmeler sonucunda S4_cikis_07'deki boş aralıklar 220-310 ve 440-540
  oldu (önceden 210-310 ve 440-550).
- Bu düzeltmelerden sonra bu iki video üzerinde henüz deney çalıştırılmadı.
