"""En düşük maliyetli yaya rotası (least-cost path)."""
from dataclasses import dataclass

import numpy as np
from skimage.graph import route_through_array

from .terrain import Terrain, walking_cost


class RouteError(ValueError):
    """Rota bulunamadığında ya da girdi hatalı olduğunda fırlatılır."""


@dataclass
class Route:
    coordinates: list[tuple[float, float]]  # [(boylam, enlem), ...]
    elevations: list[float]
    distance_m: float
    duration_s: float


def find_route(
    terrain: Terrain,
    start: tuple[float, float],
    end: tuple[float, float],
    max_slope_deg: float = 40.0,
) -> Route:
    """start ve end (boylam, enlem) arasında en hızlı yürüme rotasını bulur."""
    start_rc = terrain.lonlat_to_rowcol(*start)
    end_rc = terrain.lonlat_to_rowcol(*end)
    for name, rc in (("başlangıç", start_rc), ("bitiş", end_rc)):
        if not terrain.contains(*rc):
            raise RouteError(f"{name} noktası pilot bölgenin dışında")

    cost = walking_cost(terrain, max_slope_deg)
    if not (np.isfinite(cost[start_rc]) and np.isfinite(cost[end_rc])):
        raise RouteError("başlangıç ya da bitiş noktası geçilemez arazide")

    # route_through_array sonsuz değerle çalışamaz; çok büyük bir sayı kullanıyoruz.
    blocked = ~np.isfinite(cost)
    cost_for_search = np.where(blocked, 1e12, cost)
    # geometric=True: çapraz adımlar için maliyet √2 ile çarpılır
    path, total = route_through_array(
        cost_for_search, start_rc, end_rc, fully_connected=True, geometric=True
    )
    if total >= 1e12:
        raise RouteError("iki nokta arasında geçilebilir bir rota yok")

    coords = [terrain.rowcol_to_lonlat(r, c) for r, c in path]
    elevs = [float(terrain.elevation[r, c]) for r, c in path]

    # Mesafe: ardışık pikseller arasındaki 3B uzunluk (yatay + yükseklik farkı)
    rc = np.array(path, dtype=float)
    horizontal = np.hypot(*np.diff(rc, axis=0).T) * terrain.cell_size
    vertical = np.diff(np.array(elevs))
    distance = float(np.sum(np.hypot(horizontal, vertical)))

    return Route(coords, elevs, distance, float(total))
