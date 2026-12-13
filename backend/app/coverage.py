"""Çoklu gözcü / telsiz röle / drone yerleşimi: bir alanı en iyi gören N noktayı seçer.

Problem, "maksimum kapsama" problemidir (NP-zor). Açgözlü (greedy) algoritma kullanılır:
her adımda, henüz görülmeyen hedef pikselleri en çok artıran aday seçilir. Bu algoritmanın
optimumun en az (1 - 1/e) ≈ %63'ünü garanti ettiği bilinir (Nemhauser ve diğ., 1978).

Adaylar: hedef alanın içindeki ve çevresindeki yerel tepe noktaları (yükseklik modelindeki
yerel maksimumlar). Tepeler genelde en geniş görüşü verir.
"""
import numpy as np
from scipy import ndimage

from .analysis import AnalysisError, viewshed
from .region import Region


def candidate_peaks(region: Region, target: np.ndarray, margin_m: float, max_candidates: int,
                    passable: np.ndarray | None = None) -> list[tuple[int, int]]:
    """Hedef alana margin_m yakınlıktaki yerel tepeleri, yüksekliğe göre sıralı döndürür."""
    elev = np.nan_to_num(region.elevation, nan=-1e9)
    win = max(3, int(300 / region.cell_size) | 1)  # ~300 m pencere
    peaks = (elev == ndimage.maximum_filter(elev, size=win)) & (elev > -1e8)
    near = ndimage.binary_dilation(target, iterations=max(1, int(margin_m / region.cell_size)))
    peaks &= near
    if passable is not None:
        peaks &= passable
    pts = np.argwhere(peaks)
    if len(pts) == 0:
        return []
    order = np.argsort(-elev[pts[:, 0], pts[:, 1]])
    return [tuple(map(int, p)) for p in pts[order][:max_candidates]]


def place_observers(region: Region, target: np.ndarray, k: int, observer_h: float,
                    target_h: float, radius_m: float, max_candidates: int = 60,
                    fixed: list[tuple[float, float]] | None = None):
    """target (bool maske) alanını en iyi gören k noktayı seçer.

    fixed: zaten kurulmuş gözcüler (boylam, enlem); bunların gördüğü alan baştan "kapsanmış" sayılır.
    Dönüş: (kapsanan maske, seçilen noktalar, özet)
    """
    total = int(target.sum())
    if total == 0:
        raise AnalysisError("hedef alan boş")
    covered = np.zeros_like(target)
    for lonlat in fixed or []:
        vis, _ = viewshed(region, lonlat, observer_h, target_h, radius_m)
        covered |= vis & target

    cands = candidate_peaks(region, target, radius_m * 0.5, max_candidates)
    if not cands:
        raise AnalysisError("hedef alanın çevresinde aday tepe bulunamadı")
    views = []
    for r, c in cands:
        lon, lat = region.rowcol_to_lonlat(r, c)
        vis, _ = viewshed(region, (float(lon), float(lat)), observer_h, target_h, radius_m)
        views.append(vis & target)

    chosen = []
    for _ in range(k):
        gains = [int((v & ~covered).sum()) for v in views]
        best = int(np.argmax(gains))
        if gains[best] == 0:
            break
        covered |= views[best]
        r, c = cands[best]
        lon, lat = region.rowcol_to_lonlat(r, c)
        chosen.append({
            "order": len(chosen) + 1,
            "lon": round(float(lon), 6), "lat": round(float(lat), 6),
            "elevation_m": round(float(region.elevation[r, c]), 1),
            "gain_percent": round(gains[best] / total * 100, 1),
            "cumulative_percent": round(float(covered.sum()) / total * 100, 1),
        })
        views[best] = np.zeros_like(target)
    summary = {
        "target_km2": round(total * region.cell_size ** 2 / 1e6, 2),
        "covered_percent": round(float(covered.sum()) / total * 100, 1),
        "candidates": len(cands),
    }
    return covered, chosen, summary
