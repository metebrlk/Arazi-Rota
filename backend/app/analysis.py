"""Alan analizleri: ulaşılabilirlik (arama alanı) ve görüş alanı (viewshed)."""
import numpy as np
from skimage.measure import find_contours

from .graph import CostGraph
from .region import Region


class AnalysisError(ValueError):
    pass


def _contours_geojson(region: Region, field: np.ndarray, levels, prop: str) -> dict:
    """Bir raster alanından eş değer eğrileri (kontur) GeoJSON çizgileri olarak çıkarır."""
    features = []
    for level in levels:
        for line in find_contours(field, level):
            if len(line) < 4:
                continue
            lons, lats = region.rowcol_to_lonlat(line[:, 0] - 0.5, line[:, 1] - 0.5)
            coords = [[round(float(x), 6), round(float(y), 6)] for x, y in zip(lons, lats)]
            features.append({"type": "Feature", "properties": {prop: level},
                             "geometry": {"type": "LineString", "coordinates": coords}})
    return {"type": "FeatureCollection", "features": features}


def reachability(region: Region, graph: CostGraph, lonlat, minutes: float,
                 direction: str = "from") -> tuple[np.ndarray, dict, dict]:
    """Bir noktadan (from) ya da bir noktaya (to) verilen sürede yürüyerek ulaşılabilen alan.

    Arama-kurtarmada iki kullanım:
      * from: kayıp kişinin son görüldüğü yerden X dakikada ulaşabileceği alan (arama alanı)
      * to:   ekibin X dakikada hangi bölgelerden bu noktaya (ör. toplanma alanına) ulaşabileceği
    Dönüş: (dakika cinsinden süre rasteri, eş-süre konturları, istatistik)
    """
    row, col = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(row, col):
        raise AnalysisError("nokta pilot bölgenin dışında")
    limit_s = minutes * 60
    times = graph.travel_times(graph.node(row, col), reverse=(direction == "to"), limit=limit_s)
    t_min = (times / 60).reshape(graph.shape)
    return (t_min, *reach_summary(region, t_min, minutes))


def reach_summary(region: Region, t_min: np.ndarray, minutes: float) -> tuple[dict, dict]:
    """Süre rasterinden eş-süre konturları ve alan istatistiği (yaya, araç, karışık için ortak)."""
    reach = np.isfinite(t_min)
    if reach.sum() <= 1:
        raise AnalysisError("nokta geçilemez arazide")

    step = _nice_step(minutes)
    levels = [m for m in np.arange(step, minutes + 1e-9, step)]
    filled = np.where(reach, t_min, minutes * 2)
    contours = _contours_geojson(region, filled, levels, "minutes")
    area_km2 = reach.sum() * region.cell_size ** 2 / 1e6
    return contours, {"area_km2": round(float(area_km2), 2), "levels": levels}


def _nice_step(minutes: float) -> float:
    for step in (5, 10, 15, 30, 60, 120):
        if minutes / step <= 6:
            return step
    return 240


def viewshed(region: Region, lonlat, observer_h: float = 1.7, target_h: float = 1.7,
             radius_m: float = 5000.0) -> tuple[np.ndarray, dict]:
    """Bir gözlem noktasından görülebilen pikseller.

    Yöntem: gözlemciden yarıçap karesinin kenarındaki her piksele bir ışın çizilir.
    Işın boyunca "şimdiye kadarki en büyük dikey açı" tutulur; bir pikselin hedef
    yüksekliğinin açısı bu değerden büyük ya da eşitse piksel görünür.
    Dünya eğriliği ve atmosferik kırılma (k = 0.13) hesaba katılır.

    Kullanım: gözcü, drone ya da telsiz röle noktası yerleştirme.
    """
    row0, col0 = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(row0, col0):
        raise AnalysisError("nokta pilot bölgenin dışında")
    elev = region.elevation
    h, w = elev.shape
    res = region.cell_size
    z0 = elev[row0, col0] + observer_h
    if not np.isfinite(z0):
        raise AnalysisError("gözlem noktasında yükseklik verisi yok")

    n = int(radius_m / res)
    visible = np.zeros((h, w), dtype=bool)
    visible[row0, col0] = True
    earth_r = 6_371_000.0
    k = 0.13

    # Kare çevresindeki hedef pikseller
    edge = []
    for i in range(-n, n + 1):
        edge += [(-n, i), (n, i), (i, -n), (i, n)]
    steps = np.arange(1, n + 1)
    for dr, dc in set(edge):
        length = max(abs(dr), abs(dc))
        t = steps[:length] / length
        rr = np.rint(row0 + t * dr).astype(int)
        cc = np.rint(col0 + t * dc).astype(int)
        inside = (rr >= 0) & (rr < h) & (cc >= 0) & (cc < w)
        rr, cc = rr[inside], cc[inside]
        if rr.size == 0:
            continue
        dist = np.hypot(rr - row0, cc - col0) * res
        within = dist <= radius_m
        rr, cc, dist = rr[within], cc[within], dist[within]
        if rr.size == 0:
            continue
        drop = dist ** 2 / (2 * earth_r) * (1 - k)
        ground = elev[rr, cc] - drop
        terrain_angle = (ground - z0) / dist
        target_angle = (ground + target_h - z0) / dist
        horizon = np.maximum.accumulate(np.nan_to_num(terrain_angle, nan=-np.inf))
        # Bir pikselin önündeki engel: kendisinden önceki piksellerin en büyük açısı
        prev = np.concatenate([[-np.inf], horizon[:-1]])
        visible[rr, cc] |= target_angle >= prev

    yy, xx = np.ogrid[:h, :w]
    disk = (yy - row0) ** 2 + (xx - col0) ** 2 <= n ** 2
    visible &= disk
    stats = {
        "visible_km2": round(float(visible.sum() * res ** 2 / 1e6), 2),
        "visible_percent": round(float(visible.sum() / max(disk.sum(), 1) * 100), 1),
        "observer_elevation_m": round(float(elev[row0, col0]), 1),
    }
    return visible, stats
