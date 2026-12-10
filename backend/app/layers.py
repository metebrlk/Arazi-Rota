"""Rasterleri haritada üst üste gösterilecek şeffaf PNG görüntülere çevirir."""
import io

import numpy as np
from PIL import Image

from .region import LANDCOVER, Region, slope_degrees


def to_png(rgba: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _hex(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def hillshade(region: Region, azimuth: float = 315, altitude: float = 45) -> np.ndarray:
    dz_dy, dz_dx = np.gradient(region.elevation, region.cell_size)
    slope = np.arctan(np.hypot(dz_dx, dz_dy))
    aspect = np.arctan2(-dz_dx, dz_dy)
    az, alt = np.radians(360 - azimuth + 90), np.radians(altitude)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    gray = np.clip(shade * 255, 0, 255).astype(np.uint8)
    rgba = np.zeros((*gray.shape, 4), np.uint8)
    rgba[..., :3] = gray[..., None]
    # Düz alanlar şeffaf, gölgeler koyu görünsün
    rgba[..., 3] = np.clip((255 - gray) * 0.9 + 40, 0, 255).astype(np.uint8)
    return rgba


# Eğim sınıfları: (üst sınır derece, renk)
SLOPE_CLASSES = [(5, "#1a9850"), (15, "#91cf60"), (25, "#fee08b"), (35, "#fc8d59"), (90, "#d73027")]


def slope_layer(region: Region) -> np.ndarray:
    s = slope_degrees(region.elevation, region.cell_size)
    rgba = np.zeros((*s.shape, 4), np.uint8)
    lower = 0
    for upper, color in SLOPE_CLASSES:
        m = (s >= lower) & (s < upper)
        rgba[m, :3] = _hex(color)
        rgba[m, 3] = 170
        lower = upper
    return rgba


def landcover_layer(region: Region) -> np.ndarray:
    lc = region.landcover
    rgba = np.zeros((*lc.shape, 4), np.uint8)
    for code, (_, color) in LANDCOVER.items():
        m = lc == code
        rgba[m, :3] = _hex(color)
        rgba[m, 3] = 160
    return rgba


def paths_layer(region: Region) -> np.ndarray:
    colors = {1: "#333333", 2: "#8c510a", 3: "#e7298a"}
    rgba = np.zeros((*region.paths.shape, 4), np.uint8)
    for cls, color in colors.items():
        m = region.paths == cls
        rgba[m, :3] = _hex(color)
        rgba[m, 3] = 230
    return rgba


def reachability_layer(t_min: np.ndarray, minutes: float) -> np.ndarray:
    """Süreye göre renk: yakın = koyu turuncu, uzak = açık sarı."""
    reach = np.isfinite(t_min)
    frac = np.clip(np.nan_to_num(t_min / minutes, nan=1, posinf=1), 0, 1)
    near, far = np.array([189, 0, 38]), np.array([255, 237, 160])
    rgb = near + (far - near) * frac[..., None]
    rgba = np.zeros((*t_min.shape, 4), np.uint8)
    rgba[..., :3] = rgb.astype(np.uint8)
    rgba[..., 3] = np.where(reach, 150, 0)
    return rgba


def viewshed_layer(visible: np.ndarray) -> np.ndarray:
    rgba = np.zeros((*visible.shape, 4), np.uint8)
    rgba[visible] = (0, 200, 255, 140)
    return rgba


STATIC_LAYERS = {
    "hillshade": ("Gölgeli kabartma", hillshade),
    "slope": ("Eğim", slope_layer),
    "landcover": ("Arazi örtüsü", landcover_layer),
    "paths": ("Yol ve patikalar (OSM)", paths_layer),
}
