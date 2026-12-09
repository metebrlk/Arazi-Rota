"""Gerçek veri indirilmeden önce uygulamayı denemek için yapay bir yükseklik modeli üretir.

İçinde iki tepe ve aralarında bir vadi var. Çıktı: data/dem.tif (UTM, 30 m çözünürlük).

Kullanım:
    python scripts/make_demo_dem.py --lon 36.16 --lat 36.20
"""
import argparse
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import from_origin


def utm_crs_for(lon: float, lat: float) -> CRS:
    zone = int((lon + 180) // 6) + 1
    return CRS.from_epsg((32600 if lat >= 0 else 32700) + zone)


def synthetic_elevation(size: int) -> np.ndarray:
    y, x = np.mgrid[0:size, 0:size] / size
    hill1 = 600 * np.exp(-(((x - 0.35) ** 2 + (y - 0.4) ** 2) / 0.02))
    hill2 = 450 * np.exp(-(((x - 0.7) ** 2 + (y - 0.65) ** 2) / 0.03))
    ridge = 150 * np.sin(6 * x) * np.cos(4 * y)
    return (200 + hill1 + hill2 + ridge).astype("float32")


def write_demo_dem(out: Path, lon: float, lat: float, size: int = 300, cell: float = 30.0) -> Path:
    crs = utm_crs_for(lon, lat)
    cx, cy = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(lon, lat)
    half = size * cell / 2
    transform = from_origin(cx - half, cy + half, cell, cell)
    out.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        out, "w", driver="GTiff", width=size, height=size, count=1,
        dtype="float32", crs=crs, transform=transform, nodata=-9999,
    ) as dst:
        dst.write(synthetic_elevation(size), 1)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lon", type=float, default=36.16)
    p.add_argument("--lat", type=float, default=36.20)
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "dem.tif")
    a = p.parse_args()
    print("Yazıldı:", write_demo_dem(a.out, a.lon, a.lat))
