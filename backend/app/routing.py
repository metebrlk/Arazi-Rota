"""Ara noktalı en hızlı yaya rotası ve rota istatistikleri."""
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from .graph import CostGraph
from .region import LANDCOVER, PATH_NAMES, Region, slope_degrees


class RouteError(ValueError):
    """Rota bulunamadığında ya da girdi hatalı olduğunda fırlatılır."""


@dataclass
class Route:
    rows: np.ndarray
    cols: np.ndarray
    coordinates: list[list[float]]      # [[boylam, enlem], ...]
    elevations: list[float]
    cum_distance_m: list[float]         # her noktaya kadar yürünen mesafe
    cum_time_s: list[float]             # her noktaya kadar geçen süre
    waypoint_index: list[int]           # ara noktaların coordinates içindeki sırası
    stats: dict = field(default_factory=dict)


def _locate(region: Region, graph: CostGraph, lonlat, name: str) -> int:
    row, col = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(row, col):
        raise RouteError(f"{name} pilot bölgenin dışında")
    node = graph.node(row, col)
    if graph.forward.indptr[node] == graph.forward.indptr[node + 1]:
        raise RouteError(f"{name} geçilemez arazide (su, çok dik yamaç ya da veri yok)")
    return node


def _leg(graph: CostGraph, src: int, dst: int) -> tuple[list[int], np.ndarray]:
    times, pred = graph.travel_times(src, predecessors=True)
    if not np.isfinite(times[dst]):
        raise RouteError("iki nokta arasında geçilebilir bir rota yok")
    path = [dst]
    while path[-1] != src:
        path.append(int(pred[path[-1]]))
    path.reverse()
    return path, times


def find_route(region: Region, graph: CostGraph, points: list) -> Route:
    """points: [[boylam, enlem], ...] en az 2 nokta. Noktalar sırayla ziyaret edilir."""
    if len(points) < 2:
        raise RouteError("en az iki nokta gerekli")
    names = ["başlangıç"] + [f"{i}. ara nokta" for i in range(1, len(points) - 1)] + ["bitiş"]
    nodes = [_locate(region, graph, p, n) for p, n in zip(points, names)]

    full: list[int] = [nodes[0]]
    seg_times: list[float] = [0.0]
    waypoint_index = [0]
    for a, b in zip(nodes, nodes[1:]):
        path, times = _leg(graph, a, b)
        base = seg_times[-1]
        full.extend(path[1:])
        seg_times.extend((base + times[path[1:]]).tolist())
        waypoint_index.append(len(full) - 1)

    rows, cols = graph.rowcol(np.array(full))
    lons, lats = region.rowcol_to_lonlat(rows, cols)
    elev = region.elevation[rows, cols]
    step_h = np.hypot(np.diff(rows), np.diff(cols)) * region.cell_size
    step_3d = np.hypot(step_h, np.diff(elev))
    cum_d = np.concatenate([[0.0], np.cumsum(step_3d)])

    route = Route(
        rows, cols,
        coordinates=[[round(float(x), 6), round(float(y), 6)] for x, y in zip(lons, lats)],
        elevations=[round(float(e), 1) for e in elev],
        cum_distance_m=[round(float(d), 1) for d in cum_d],
        cum_time_s=[round(t, 1) for t in seg_times],
        waypoint_index=waypoint_index,
    )
    route.stats = route_stats(region, route, step_3d)
    return route


def route_stats(region: Region, route: Route, step_3d: np.ndarray) -> dict:
    elev = np.array(route.elevations)
    diff = np.diff(elev)
    slope = slope_degrees(region.elevation, region.cell_size)[route.rows, route.cols]

    # Her adımın mesafesini, adımın vardığı pikselin arazi türüne/yol sınıfına yaz
    lc = region.landcover[route.rows[1:], route.cols[1:]]
    pc = region.paths[route.rows[1:], route.cols[1:]]
    total = float(step_3d.sum()) or 1.0
    by_lc, by_path = Counter(), Counter()
    for code, d in zip(lc.tolist(), step_3d.tolist()):
        by_lc[code] += d
    for code, d in zip(pc.tolist(), step_3d.tolist()):
        by_path[code] += d

    def breakdown(counter, names):
        return [
            {"code": int(k), "name": names.get(k, "Bilinmiyor"), "distance_m": round(v, 1), "percent": round(100 * v / total, 1)}
            for k, v in counter.most_common()
        ]

    return {
        "distance_m": round(total, 1),
        "duration_s": route.cum_time_s[-1],
        "ascent_m": round(float(diff[diff > 0].sum()), 1),
        "descent_m": round(float(-diff[diff < 0].sum()), 1),
        "min_elevation_m": round(float(elev.min()), 1),
        "max_elevation_m": round(float(elev.max()), 1),
        "max_slope_deg": round(float(slope.max()), 1),
        "landcover": breakdown(by_lc, {k: v[0] for k, v in LANDCOVER.items()}),
        "surface": breakdown(by_path, PATH_NAMES),
    }


def route_overlap(region: Region, a: Route, b: Route, tolerance_m: float = 60.0) -> float:
    """b rotasının yüzde kaçı a rotasına tolerance_m'den yakın? (iki model kıyaslaması için)"""
    from scipy.spatial import cKDTree

    ta = cKDTree(np.column_stack([a.rows, a.cols]) * region.cell_size)
    d, _ = ta.query(np.column_stack([b.rows, b.cols]) * region.cell_size)
    return round(float((d <= tolerance_m).mean() * 100), 1)
