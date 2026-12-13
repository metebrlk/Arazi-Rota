"""Sahadan gelen GPS izini (GPX) analiz eder ve plan rotasıyla karşılaştırır.

Ekip görevden döndüğünde GPS cihazındaki izi yükler. Sistem:
  * İzin mesafesini, tırmanışını ve (zaman damgası varsa) gerçek süresini hesaplar,
  * Aynı izi modelin ne kadar sürede yürüneceğini tahmin ettiğini hesaplar (model doğrulaması),
  * Plan rotası verilmişse izin plandan ne kadar saptığını ölçer.

Bu, araştırma tarafında da kullanılır: gerçek süre / model süresi oranı, Tobler'in bu arazide
ne kadar iyi tahmin yaptığını gösterir.
"""
import numpy as np
from scipy.spatial import cKDTree

from .analysis import AnalysisError
from .graph import CostGraph
from .region import Region


def _track_cells(region: Region, track):
    rc = np.array([region.lonlat_to_rowcol(lon, lat) for lon, lat in track])
    inside = (rc[:, 0] >= 0) & (rc[:, 0] < region.shape[0]) & (rc[:, 1] >= 0) & (rc[:, 1] < region.shape[1])
    return rc, inside


def model_time_along(region: Region, graph: CostGraph, rc: np.ndarray) -> float | None:
    """İzin geçtiği hücre dizisini, grafın kenar ağırlıklarıyla yürür (en kısa yol değil, izin kendisi).

    Ardışık hücreler komşu değilse (seyrek GPS noktası) aradaki parça Dijkstra ile değil,
    düz çizgi üzerindeki hücrelerle doldurulur.
    """
    cells = [tuple(rc[0])]
    for (r0, c0), (r1, c1) in zip(rc[:-1], rc[1:]):
        n = int(max(abs(r1 - r0), abs(c1 - c0)))
        for t in np.linspace(0, 1, n + 1)[1:]:
            cell = (int(round(r0 + t * (r1 - r0))), int(round(c0 + t * (c1 - c0))))
            if cell != cells[-1]:
                cells.append(cell)
    g = graph.forward
    total = 0.0
    for a, b in zip(cells[:-1], cells[1:]):
        i, j = graph.node(*a), graph.node(*b)
        row = slice(g.indptr[i], g.indptr[i + 1])
        hit = np.nonzero(g.indices[row] == j)[0]
        if hit.size == 0:
            return None  # iz geçilemez sayılan bir kenardan geçiyor (çok dik, su...)
        total += float(g.data[row][hit[0]])
    return total


def compare_track(region: Region, track, times, planned, graph: CostGraph) -> dict:
    rc, inside = _track_cells(region, track)
    if inside.sum() < 2:
        raise AnalysisError("izin bölge içinde kalan kısmı çok kısa")
    xy = rc[inside] * region.cell_size
    elev = region.elevation[rc[inside, 0], rc[inside, 1]]
    step = np.hypot(np.hypot(*np.diff(xy, axis=0).T), np.diff(elev))
    dz = np.diff(elev)
    out = {
        "points": int(len(track)),
        "points_inside": int(inside.sum()),
        "distance_m": round(float(step.sum()), 1),
        "ascent_m": round(float(dz[dz > 0].sum()), 1),
        "descent_m": round(float(-dz[dz < 0].sum()), 1) + 0.0,
    }
    mt = model_time_along(region, graph, rc[inside])
    out["model_duration_s"] = round(mt, 1) if mt is not None else None

    if times and len(times) == len(track):
        t = np.array([x if x is not None else np.nan for x in times], float)[inside]
        if np.isfinite(t[0]) and np.isfinite(t[-1]) and t[-1] > t[0]:
            actual = float(t[-1] - t[0])
            out["actual_duration_s"] = round(actual, 1)
            if mt:
                out["actual_to_model_ratio"] = round(actual / mt, 3)

    if planned is not None:
        tree = cKDTree(np.column_stack([planned.rows, planned.cols]) * region.cell_size)
        d, _ = tree.query(xy)
        out["deviation"] = {
            "mean_m": round(float(d.mean()), 1),
            "max_m": round(float(d.max()), 1),
            "within_60m_percent": round(float((d <= 60).mean() * 100), 1),
            "planned_distance_m": planned.stats["distance_m"],
            "planned_duration_s": planned.stats["duration_s"],
        }
    return out
