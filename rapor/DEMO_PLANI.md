# Canlı Gösterim Planı

Toplam süre: yaklaşık **4 dakika**. Sunumdaki "Canlı gösterim" slaytında
(11. slayt) yapılır. Sayılar raporla aynı kaynaktan
(`rapor/latex/uretilen/degerler.tex`) alınmıştır.

## Hazırlık (sunumdan önce)

1. Depo güncel olsun; sanal ortamı etkinleştirin ve kurulumu sınayın:
   ```powershell
   cd P5_takip
   venv\Scripts\activate
   python kurulum_testi.py
   ```
2. Videoların `videolar/` klasöründe olduğunu kontrol edin (S1_normal_04,
   S1_normal_05, S3_kapanma_01, S4_cikis_07 gerekli). Yoksa:
   ```powershell
   python sentetik_video.py
   python veri_seti_indir.py
   ```
   S4_cikis_07 kendi çekimimizdir; `kendi_video_hazirla.py` ile
   `kendi_videolar_ham/` klasöründen yeniden üretilir.
3. **Yedekler (sırayla):**
   - **Birinci yedek: sunuma gömülü iki video** (12. ve 13. slayt). Sunumun
     içinde olduğu için başka program gerekmez; slaytta videoya tıklayın.
     - 12. slayt: S4_cikis_06, CSRT (10,4 s).
     - 13. slayt: S4_cikis_07, solda CSRT, sağda KCF, aynı kareler (20,4 s).
       Oynatmadan önce görünen kare 251'de kişi kadraj dışındadır: CSRT "Takip
       başarılı", KCF "Takip kaybedildi" der. Adım 2'nin yerine geçer.
     - Ayrıca 23–27. slaytlarda her senaryodan bir OTB videosu (CSRT | KCF,
       ince beyaz kutu GT) gömülüdür; canlı gösterimin parçası değildir, ama
       gerekirse normal takip ve kayıp örneği olarak gösterilebilir.
     - Kaynak dosyalar `ciktilar/sunum_videolari/`; `python sunum_videolari.py
       --yenile` ile yeniden üretilir (ffmpeg gerekir).
   - **İkinci yedek:** `ciktilar/demo_yedek/` (aşağıdaki tablo); diğer adımlar
     (filtre listesi, Kalman) için bu `.mp4` dosyalarını oynatın. Yeniden
   üretmek gerekirse (ROI'ler GT'nin ilk karesinden):
   ```powershell
   python main.py --video videolar\S1_normal_04.mp4 --tracker CSRT --roi 141,73,27,34 --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S4_cikis_07.mp4 --tracker CSRT --roi 568,142,197,322 --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S4_cikis_07.mp4 --tracker KCF --roi 568,142,197,322 --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S1_normal_05.mp4 --tracker CSRT --roi 125,162,74,55 --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S1_normal_05.mp4 --tracker CSRT --roi 125,162,74,55 --on-isleme clahe --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S3_kapanma_01.mp4 --tracker KCF --roi 30,200,64,96 --cikti ciktilar\demo_yedek --gostermeden
   python main.py --video videolar\S3_kapanma_01.mp4 --tracker KCF --roi 30,200,64,96 --kalman --cikti ciktilar\demo_yedek --gostermeden
   ```
4. Arayüzü bir kez açıp kapatın (`python main.py`); ilk açılış yavaş olabilir.
5. Ekran çözünürlüğünü projeksiyona göre ayarlayın; pencere tam görünmeli.

### Yedek videolar (`ciktilar/demo_yedek/`)

| Dosya | Adım | Ne gösterir |
|---|---|---|
| `S1_normal_04_CSRT.mp4` | 1 | Normal takip; 537 karenin hiçbiri LOST değil |
| `S4_cikis_07_CSRT.mp4` | 2 | Hedef kadraj dışındayken CSRT "Takip başarılı" demeyi sürdürür (611 karede 0 LOST) |
| `S4_cikis_07_KCF.mp4` | 2 | KCF kare 201'de kaybı bildirir; hedef kadraj dışındayken LOST kalır |
| `S1_normal_05_CSRT.mp4` | 3 | Filtresiz CSRT: Twinnings'te takip kaybı bildirir (472 karenin 226'sı LOST) |
| `S1_normal_05_CSRT_clahe.mp4` | 3 | CSRT + CLAHE: hiç LOST yok, ama kutu hedeften kayıyor (sessiz başarısızlık) |
| `S3_kapanma_01_KCF.mp4` | 4 | Kalman kapalı: kare 112'de kayıp, takip geri gelmez |
| `S3_kapanma_01_KCF_kalman.mp4` | 4 | Kalman açık: kare 160'ta şablonla yeniden tespit (skor 0,66) |

Her videonun yanında aynı adla `.csv`, `_olaylar.csv`, `_rota.png` ve
`_hiz.png` dosyaları da vardır.

## Adım 1 - Normal takip (CSRT) - ~45 saniye

- Video: **`videolar/S1_normal_04.mp4`** (OTB "David2": masa başındaki
  kişinin yüzü).
- `python main.py` → **Video Aç** → sağ altta video bilgilerini (320x240,
  30 fps, 537 kare) gösterin.
- **ROI Seç** → yüzün çevresine sıkı bir kutu çizin. Tracker: **CSRT**,
  ön işleme: **yok**, Kalman: **kapalı** → **Takibi Başlat**.
- Gösterilecekler: yeşil kutu, mavi rota, sağ panelde kare / zaman / merkez /
  hız, yeşil "Takip başarılı" yazısı.
- Söylenecek: deneyde CSRT bu videoda kayıpsız, ortalama IoU 0,829.

## Adım 2 - Kadrajdan çıkan hedef: CSRT ve KCF (kendi çekimimiz) - ~1,5 dakika

- Video: **`videolar/S4_cikis_07.mp4`** (dış mekân, elde çekim; kişi önce sağ,
  sonra sol kenardan kadrajdan çıkıp geri girer).
- **ROI Seç** → kişinin gövdesini kapsayan kutu. Tracker: **CSRT** →
  **Takibi Başlat**.
- Gösterilecekler: yaklaşık 7. saniyeden sonra kişi kadrajın dışındayken
  kutu ağaç ve zemin üzerinde kalır, panel yine **"Takip başarılı"** der.
- Söylenecek: hedefin görünmediği 21 GT karesinin 21'inde CSRT "OK" dedi;
  track-loss %0,0 olduğu için yalnızca kayıp oranına baksaydık CSRT'yi
  kusursuz sanırdık. Nedeni CSRT'nin gevşek kayıp eşiği (tepe değer < 0,035)
  ve dokulu arka plan; elde çekimin sarsıntısı da katkıda bulunmuş olabilir
  (ölçülmedi).
- Aynı videoyu **KCF** ile başlatın: KCF yaklaşık 6,7. saniyede (kare 201)
  kırmızı çerçeve ve "Takip kaybedildi" uyarısı verir ve hedef kadraj
  dışındayken kayıpta kalır.
- Söylenecek: KCF kaybı doğru bildiriyor (yanlış takip 0), ama erken
  kaybettiği için IoU'su da düşük (0,328). Ödünleşim: kayıp bildirmek ile
  yanlış yeri izlemek.

## Adım 3 - Ön işleme filtresi açılır listesi - ~45 saniye

- Video: **`videolar/S1_normal_05.mp4`** (OTB "Twinnings"), Tracker: **CSRT**.
- Sağ paneldeki **Ön işleme filtresi** listesini açın ve seçenekleri gösterin:
  yok, gauss, medyan, bilateral, keskinleştirme, clahe. Varsayılanın **yok**
  olduğunu ve ana deneylerde hiçbir filtre kullanılmadığını söyleyin.
- **clahe** seçip takibi başlatın: CSRT hiç kayıp bildirmez.
- Söylenecek: filtresiz koşuda track-loss %47,9 idi, CLAHE ile %0,0; ama
  kayma %44,8. Yani CLAHE kaybı önlemedi, gizledi. Hiçbir filtre tutarlı bir
  iyileşme sağlamadı. (Zaman kısaysa bu adımı yedek videolarla gösterin.)

## Adım 4 - Kalman ve yeniden tespit (S3) - ~1 dakika

- Video: **`videolar/S3_kapanma_01.mp4`** (sentetik; nesne bir sütunun
  arkasından geçer). ROI: soldaki renkli nesne. Tracker: **KCF**.
- Önce Kalman **kapalı**: nesne sütunun arkasına girince (yaklaşık 3,7. saniye,
  kare 112) "Takip kaybedildi"; nesne çıkınca takip geri gelmez.
- Sonra Kalman **açık**: kayıp anında sarı tahmin işareti görünür; nesne
  sütundan çıkınca (yaklaşık 5,3. saniye, kare 160) şablon eşleşmesiyle
  yeniden bulunur.
- Söylenecek: bu videoda KCF'nin IoU'su 0,487'den 0,820'ye çıkıyor. Tahmin
  edilen kareler CSV'ye yine LOST yazılır (dürüst ölçüm). Yeniden tespit
  bazı videolarda yanlış yere kilitlenebiliyor (Biker örneği, hata analizi
  slaytı).

## Bir sorun çıkarsa

- Arayüz açılmazsa veya takip beklenenden farklı giderse: önce 12. ve 13.
  slayttaki gömülü videoları oynatın; diğer adımlar için `ciktilar/demo_yedek/`
  videolarını kullanın.
- ROI büyük çizilirse arka plan da öğrenilir; yalnızca hedefi kapsayan sıkı
  bir kutu çizin.
- CSRT ile KCF arasındaki hız farkı sorulursa: arayüz videoyu kendi fps'inde
  oynatır; ölçülen işlem hızları raporda ve "Ana sonuçlar" slaytındadır.
