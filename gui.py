"""
gui.py - Kullanıcı arayüzü (Tkinter)
====================================
Sorumlu: 4. kişi (GUI ve entegrasyon)

Amaç:
    Kullanıcının video seçmesini, tracker türünü (CSRT/KCF) belirlemesini,
    takibi başlatıp durdurmasını ve sonuçları görmesini sağlayan grafik arayüz.

Durum:
    ŞİMDİLİK uygulama OpenCV penceresiyle (cv2.imshow + klavye kısayolları)
    çalışacak; bkz. main.py. Tkinter arayüzü projenin ilerleyen aşamasında
    bu dosyaya eklenecek. Bu yüzden aşağıda yalnızca boş bir sınıf iskeleti var.

Planlanan özellikler (öneri):
    - Video dosyası seç butonu (filedialog)
    - Tracker türü seçimi (CSRT / KCF)
    - Başlat / Durdur / ROI Seç butonları
    - Anlık durum bilgisi (kare no, status, hız)
    - Sonuç CSV ve grafiklerini kaydetme
"""


class TakipArayuzu:
    """Tkinter tabanlı takip arayüzü (ileride doldurulacak)."""

    def __init__(self, kok=None):
        """Arayüzü oluşturur.

        Girdi:
            kok (tkinter.Tk | None): Ana pencere; None ise yenisi oluşturulur.
        """
        # TODO (4. kişi): pencere, butonlar ve etiketleri oluştur.
        raise NotImplementedError

    def calistir(self):
        """Arayüz ana döngüsünü (mainloop) başlatır."""
        # TODO (4. kişi): self.kok.mainloop()
        raise NotImplementedError
