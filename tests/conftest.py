"""Testlerin proje modüllerini bulabilmesi için proje klasörünü yola ekler."""

import os
import sys

PROJE_KLASORU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJE_KLASORU not in sys.path:
    sys.path.insert(0, PROJE_KLASORU)
