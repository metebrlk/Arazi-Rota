"""Uygulama ayarları. Değerler ortam değişkenlerinden okunur."""
import os
from pathlib import Path

# Proje kök dizini (backend/app -> backend -> kök)
ROOT_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT_DIR / "data"))

# Hangi pilot bölgenin verisi kullanılacak (data/<REGION>/ klasörü)
REGION = os.environ.get("REGION", "antakya")
REGION_DIR = Path(os.environ.get("REGION_DIR", DATA_DIR / REGION))

FRONTEND_DIR = Path(os.environ.get("FRONTEND_DIR", ROOT_DIR / "frontend"))
