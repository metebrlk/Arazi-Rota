"""Uygulama ayarları. Değerler ortam değişkenlerinden okunur."""
import os
from pathlib import Path

# Proje kök dizini (backend/app -> backend -> kök)
ROOT_DIR = Path(__file__).resolve().parents[2]

# Hazırlanmış veri dosyalarının bulunduğu klasör
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT_DIR / "data"))

# Rota için kullanılan yükseklik modeli (metre cinsinden, UTM gibi projeksiyonlu bir CRS'te olmalı)
DEM_PATH = Path(os.environ.get("DEM_PATH", DATA_DIR / "dem.tif"))

# Statik ön yüz dosyaları
FRONTEND_DIR = Path(os.environ.get("FRONTEND_DIR", ROOT_DIR / "frontend"))
