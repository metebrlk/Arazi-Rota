"""Gerçek veri indirmeden denemek ve testler için yapay bir bölge üretir.

İçinde iki tepe, bir göl, bir orman bandı, bir yerleşim ve bir patika var.
Çıktı: data/demo/ (dem.tif, landcover.tif, paths.tif, region.json)

Kullanım:
    python scripts/make_demo_region.py
    REGION=demo uvicorn app.main:app   (backend klasöründe)
"""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import from_origin

CENTER = (36.16, 36.20)  # (boylam, enlem)


def utm_crs_for(lon: float, lat: float) -> CRS:
    zone = int((lon + 180) // 6) + 1
    return CRS.from_epsg((32600 if lat >= 0 else 32700) + zone)


def synthetic_layers(size: int):
    y, x = np.mgrid[0:size, 0:size] / size
    hill1 = 600 * np.exp(-(((x - 0.35) ** 2 + (y - 0.4) ** 2) / 0.02))
    hill2 = 450 * np.exp(-(((x - 0.7) ** 2 + (y - 0.65) ** 2) / 0.03))
    ridge = 60 * np.sin(6 * x) * np.cos(4 * y)
    dem = (200 + hill1 + hill2 + ridge).astype("float32")

    lc = np.full((size, size), 30, dtype="uint8")                  # çayır
    lc[(x > 0.15) & (x < 0.3)] = 10                                 # orman bandı
    lc[(x - 0.8) ** 2 + (y - 0.2) ** 2 < 0.004] = 80                # göl
    lc[(x > 0.45) & (x < 0.6) & (y > 0.75) & (y < 0.9)] = 50        # yerleşim

    paths = np.zeros((size, size), dtype="uint8")
    paths[int(size * 0.55), :] = 3                                  # doğu-batı patikası
    paths[:, int(size * 0.5)] = 1                                   # kuzey-güney yolu
    return dem, lc, paths


def write_demo_region(out: Path, lon: float = CENTER[0], lat: float = CENTER[1],
                      size: int = 200, cell: float = 30.0) -> Path:
    crs = utm_crs_for(lon, lat)
    cx, cy = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(lon, lat)
    half = size * cell / 2
    transform = from_origin(cx - half, cy + half, cell, cell)
    out.mkdir(parents=True, exist_ok=True)
    dem, lc, paths = synthetic_layers(size)
    for name, arr, nodata in (("dem", dem, -9999), ("landcover", lc, 0), ("paths", paths, None)):
        with rasterio.open(out / f"{name}.tif", "w", driver="GTiff", width=size, height=size,
                           count=1, dtype=arr.dtype, crs=crs, transform=transform, nodata=nodata) as dst:
            dst.write(arr, 1)
    meta = {"id": "demo", "name": "Yapay deneme bölgesi", "crs": crs.to_string(),
            "resolution_m": cell, "has_osm": True, "width": size, "height": size,
            "elevation_range": [float(dem.min()), float(dem.max())],
            "notes": "Gerçek bir yer değildir, test içindir."}
    (out / "region.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "demo")
    print("Yazıldı:", write_demo_region(p.parse_args().out))
