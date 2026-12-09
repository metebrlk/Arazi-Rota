"""Yükseklik modelini (DEM) okuma ve yürüme maliyeti hesaplama."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import Affine


@dataclass
class Terrain:
    elevation: np.ndarray      # yükseklik (metre), satır x sütun
    transform: Affine          # piksel <-> harita koordinatı dönüşümü
    crs: CRS                   # raster'ın koordinat sistemi (metrik olmalı)
    cell_size: float           # bir pikselin kenar uzunluğu (metre)

    def __post_init__(self) -> None:
        # WGS84 (enlem/boylam) <-> raster CRS dönüştürücüleri
        self._to_raster = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True)
        self._to_wgs84 = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)

    def lonlat_to_rowcol(self, lon: float, lat: float) -> tuple[int, int]:
        x, y = self._to_raster.transform(lon, lat)
        col, row = ~self.transform @ (x, y)
        return int(row), int(col)

    def rowcol_to_lonlat(self, row: int, col: int) -> tuple[float, float]:
        # Pikselin merkezini al (+0.5)
        x, y = self.transform @ (col + 0.5, row + 0.5)
        lon, lat = self._to_wgs84.transform(x, y)
        return lon, lat

    def contains(self, row: int, col: int) -> bool:
        rows, cols = self.elevation.shape
        return 0 <= row < rows and 0 <= col < cols


def load_terrain(path: Path) -> Terrain:
    with rasterio.open(path) as src:
        crs = CRS.from_user_input(src.crs)
        if not crs.is_projected:
            raise ValueError(
                f"{path} metrik bir CRS'te olmalı (ör. UTM). Şu anki: {crs.to_string()}"
            )
        elevation = src.read(1).astype("float64")
        if src.nodata is not None:
            elevation[elevation == src.nodata] = np.nan
        return Terrain(elevation, src.transform, crs, abs(src.transform.a))


def slope_degrees(elevation: np.ndarray, cell_size: float) -> np.ndarray:
    """Her piksel için eğimi derece cinsinden hesaplar."""
    dz_dy, dz_dx = np.gradient(elevation, cell_size)
    return np.degrees(np.arctan(np.hypot(dz_dx, dz_dy)))


def tobler_speed_kmh(slope_deg: np.ndarray) -> np.ndarray:
    """Tobler yürüyüş fonksiyonu: eğime göre yürüme hızı (km/saat).

    Düz zeminde ~5 km/s, hafif inişte en yüksek (~6 km/s), dik yamaçta çok düşük.
    Not: burada yön bilgisi yok (iniş ve çıkış aynı sayılıyor). Bu basitleştirme
    ileride yönlü maliyet modeliyle karşılaştırılacak.
    """
    gradient = np.tan(np.radians(slope_deg))
    return 6.0 * np.exp(-3.5 * np.abs(gradient - 0.05))


def walking_cost(terrain: Terrain, max_slope_deg: float = 40.0) -> np.ndarray:
    """Bir pikseli yürüyerek geçmenin süresi (saniye).

    max_slope_deg'den dik pikseller ve verisi olmayan pikseller geçilemez (sonsuz maliyet).
    """
    slope = slope_degrees(terrain.elevation, terrain.cell_size)
    speed_ms = tobler_speed_kmh(slope) / 3.6
    cost = terrain.cell_size / speed_ms
    cost[(slope > max_slope_deg) | np.isnan(terrain.elevation)] = np.inf
    return cost
