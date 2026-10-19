"""
kurulum_testi.py - Kurulum kontrolü
===================================
Kurulumdan sonra çalıştırın:  python kurulum_testi.py
OpenCV sürümünü yazdırır, CSRT ve KCF tracker'larının oluşturulabildiğini
kontrol eder.
"""

import cv2

print("OpenCV sürümü:", cv2.__version__)


def tracker_dene(ad):
    """Tracker'ı önce cv2, olmazsa cv2.legacy altından oluşturmayı dener."""
    fabrika = f"Tracker{ad}_create"
    if hasattr(cv2, fabrika):
        getattr(cv2, fabrika)()
        print(f"{ad}: OK (cv2.{fabrika})")
    elif hasattr(cv2, "legacy") and hasattr(cv2.legacy, fabrika):
        getattr(cv2.legacy, fabrika)()
        print(f"{ad}: OK (cv2.legacy.{fabrika})")
    else:
        raise RuntimeError(
            f"{ad} tracker bulunamadı. 'opencv-python' kaldırılıp yalnızca "
            "'opencv-contrib-python' kurulu olmalı."
        )


tracker_dene("CSRT")
tracker_dene("KCF")

print("Kurulum tamam")
