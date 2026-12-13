"""Helikopter iniş alanı (HLZ, Helicopter Landing Zone) adayları.

Arama-kurtarmada yaralının tahliyesi ya da ekiplerin bırakılması için düz, açık ve engelsiz
alanlar gerekir. Bu modül yükseklik modeli ve arazi örtüsünden aday alanları çıkarır.

Ölçütler (varsayılanlar, ayarlanabilir):
  * Eğim <= 7°: Çoğu helikopter için iniş eğimi sınırı 6-10° arasıdır.
  * Arazi örtüsü açık zemin: çayır, tarım, çıplak alan. Orman, yapı, su ve sulak alan elenir.
  * Asgari boyut: size x size piksel (30 m piksel ile 2 = 60 m kare). Hafif helikopterler için
    ~25-35 m, orta sınıf için ~50 m kare temas + yaklaşma alanı önerilir.
  * Engel payı: aday alanın çevresinde 1 piksellik halkada orman ya da yapı varsa alan elenir.

Sınırlama: 30 m çözünürlükte direk, tel, tek ağaç, kaya gibi küçük engeller görünmez.
Adaylar sahada mutlaka gözle doğrulanmalıdır.
"""
from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from .region import Region, slope_degrees

OPEN_CLASSES = (30, 40, 60)        # çayır, tarım, çıplak
OBSTACLE_CLASSES = (10, 50)        # orman, yapılaşmış


@dataclass
class HLZParams:
    max_slope_deg: float = 7.0
    size: int = 2                  # kare kenarı, piksel
    obstacle_buffer: int = 1       # engel payı, piksel
    limit: int = 50


def find_hlz(region: Region, p: HLZParams, center=None, radius_m: float | None = None):
    """Aday alanları bulur. center (boylam, enlem) ve radius_m verilirse sadece o çember içinde arar.

    Dönüş: (uygunluk maskesi, adaylar listesi)
    """
    slope = slope_degrees(region.elevation, region.cell_size)
    lc = region.landcover
    open_ground = np.isin(lc, OPEN_CLASSES) & (slope <= p.max_slope_deg)
    obstacles = np.isin(lc, OBSTACLE_CLASSES) | (lc == 80) | (lc == 90)
    if p.obstacle_buffer > 0:
        obstacles = ndimage.binary_dilation(obstacles, iterations=p.obstacle_buffer)
    ok = open_ground & ~obstacles

    # Asgari boyut: size x size karenin tamamı uygun olmalı (morfolojik aşındırma + geri genişletme)
    square = np.ones((p.size, p.size), bool)
    core = ndimage.binary_erosion(ok, square, border_value=0)
    usable = ndimage.binary_dilation(core, square) & ok

    if center is not None and radius_m:
        r0, c0 = region.lonlat_to_rowcol(*center)
        yy, xx = np.ogrid[:usable.shape[0], :usable.shape[1]]
        usable &= (yy - r0) ** 2 + (xx - c0) ** 2 <= (radius_m / region.cell_size) ** 2

    labels, n = ndimage.label(usable, structure=np.ones((3, 3)))
    if n == 0:
        return usable, []
    idx = np.arange(1, n + 1)
    sizes = ndimage.sum(usable, labels, idx)
    mean_slope = ndimage.mean(slope, labels, idx)
    centers = ndimage.center_of_mass(usable, labels, idx)
    order = np.lexsort((mean_slope, -sizes))  # önce büyük, sonra düz
    out = []
    cell_area = region.cell_size ** 2
    for i in order[: p.limit]:
        # Merkez, alanın içinde kalan en yakın piksele oturtulur (L şekilli alanlar için)
        cy, cx = centers[i]
        pts = np.argwhere(labels == i + 1)
        r, c = pts[np.argmin((pts[:, 0] - cy) ** 2 + (pts[:, 1] - cx) ** 2)]
        lon, lat = region.rowcol_to_lonlat(r, c)
        lc_main = int(np.bincount(lc[labels == i + 1]).argmax())
        out.append({
            "rank": len(out) + 1,
            "lon": round(float(lon), 6), "lat": round(float(lat), 6),
            "area_m2": round(float(sizes[i] * cell_area)),
            "mean_slope_deg": round(float(mean_slope[i]), 1),
            "elevation_m": round(float(region.elevation[r, c]), 1),
            "landcover": int(lc_main),
        })
    return usable, out
