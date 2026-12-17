"""Pilot bölge verisi: yükseklik, arazi örtüsü, yol/patika rasterleri ve koordinat dönüşümleri.

Üç raster de prepare_region.py tarafından aynı UTM ızgarasına hizalanmıştır,
yani aynı [satır, sütun] her üçünde de aynı yere karşılık gelir.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import Affine

# ESA WorldCover sınıfları: kod -> (Türkçe ad, resmi renk)
LANDCOVER = {
    10: ("Ağaçlık / orman", "#006400"),
    20: ("Çalılık", "#ffbb22"),
    30: ("Çayır", "#ffff4c"),
    40: ("Tarım alanı", "#f096ff"),
    50: ("Yapılaşmış alan", "#fa0000"),
    60: ("Çıplak / seyrek bitki", "#b4b4b4"),
    70: ("Kar ve buz", "#f0f0f0"),
    80: ("Su", "#0064c8"),
    90: ("Sulak alan", "#0096a0"),
    95: ("Mangrov", "#00cf75"),
    100: ("Yosun ve liken", "#fae6a0"),
}

PATH_NAMES = {0: "Arazi (yol yok)", 1: "Araç yolu", 2: "Toprak yol", 3: "Patika"}


@dataclass
class Region:
    meta: dict
    elevation: np.ndarray   # metre, float64
    landcover: np.ndarray   # WorldCover sınıf kodu, uint8
    paths: np.ndarray       # 0 yok, 1 araç yolu, 2 toprak yol, 3 patika
    transform: Affine
    crs: CRS
    _to_utm: Transformer = field(init=False, repr=False)
    _to_wgs: Transformer = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._to_utm = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self._to_wgs = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)

    # --- temel özellikler ---
    @property
    def shape(self) -> tuple[int, int]:
        return self.elevation.shape

    @property
    def cell_size(self) -> float:
        return abs(self.transform.a)

    # --- koordinat dönüşümleri ---
    def lonlat_to_rowcol(self, lon: float, lat: float) -> tuple[int, int]:
        x, y = self._to_utm.transform(lon, lat)
        col, row = ~self.transform @ (x, y)
        return int(np.floor(row)), int(np.floor(col))

    def rowcol_to_lonlat(self, rows, cols):
        """Piksel merkezlerini (boylam, enlem) dizilerine çevirir. Skaler ya da dizi alır."""
        rows, cols = np.asarray(rows, dtype=float), np.asarray(cols, dtype=float)
        xs = self.transform.c + (cols + 0.5) * self.transform.a
        ys = self.transform.f + (rows + 0.5) * self.transform.e
        return self._to_wgs.transform(xs, ys)

    def lonlat_to_utm(self, lon: float, lat: float) -> tuple[float, float]:
        return self._to_utm.transform(lon, lat)

    def contains(self, row: int, col: int) -> bool:
        rows, cols = self.shape
        return 0 <= row < rows and 0 <= col < cols

    def corners_lonlat(self) -> list[list[float]]:
        """Izgaranın 4 köşesi (sol üst, sağ üst, sağ alt, sol alt). MapLibre görüntü kaynağı için."""
        rows, cols = self.shape
        r = np.array([-0.5, -0.5, rows - 0.5, rows - 0.5])
        c = np.array([-0.5, cols - 0.5, cols - 0.5, -0.5])
        lons, lats = self.rowcol_to_lonlat(r, c)
        return [[round(float(lo), 6), round(float(la), 6)] for lo, la in zip(lons, lats)]


def _read(path: Path, dtype: str) -> tuple[np.ndarray, Affine, CRS]:
    with rasterio.open(path) as src:
        return src.read(1).astype(dtype), src.transform, CRS.from_user_input(src.crs)


def load_region(directory: Path) -> Region:
    meta = json.loads((directory / "region.json").read_text(encoding="utf-8"))
    meta["_dir"] = str(directory)
    elevation, transform, crs = _read(directory / "dem.tif", "float64")
    if not crs.is_projected:
        raise ValueError(f"{directory}/dem.tif metrik bir CRS'te olmalı (ör. UTM)")
    landcover, *_ = _read(directory / "landcover.tif", "uint8")
    paths_file = directory / "paths.tif"
    paths = _read(paths_file, "uint8")[0] if paths_file.exists() else np.zeros_like(landcover)
    if not (elevation.shape == landcover.shape == paths.shape):
        raise ValueError("dem, landcover ve paths rasterleri aynı boyutta olmalı")
    return Region(meta, elevation, landcover, paths, transform, crs)


def slope_degrees(elevation: np.ndarray, cell_size: float) -> np.ndarray:
    dz_dy, dz_dx = np.gradient(elevation, cell_size)
    return np.degrees(np.arctan(np.hypot(dz_dx, dz_dy)))
