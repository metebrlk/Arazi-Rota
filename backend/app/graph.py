"""Izgarayı yönlü bir grafa çevirip Dijkstra ile en kısa süreleri hesaplar.

Her piksel bir düğümdür ve 8 komşusuna yönlü kenarla bağlanır. Kenarın ağırlığı,
o adımı yürümenin süresidir (saniye). Yön önemli: aynı yamaçta çıkmak inmekten uzun sürer,
bu yüzden A->B ve B->A kenarlarının ağırlıkları farklıdır.

Dijkstra'yı scipy'nin C ile yazılmış uygulaması yapar. ~850 bin düğüm ve ~6.5 milyon
kenarda tek kaynaklı arama 1 saniye civarı sürer.
"""
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .costmodel import CostParams, surface_factor, tobler_kmh
from .region import Region

# 8 komşu + 8 "at hamlesi" (16 yön). At hamleleri rotadaki merdiven görünümünü azaltır:
# 8 yönle sadece 0°, 45°, 90° gidilebilirken 16 yönle 26.6° ve 63.4° de mümkün olur.
NEIGHBORS_8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
KNIGHT = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
NEIGHBORS = NEIGHBORS_8 + KNIGHT


def _shift(a: np.ndarray, dr: int, dc: int) -> np.ndarray:
    """a'yı (dr, dc) kadar kaydırılmış haliyle döndürür; taşan kenarlar False/0 olur."""
    out = np.zeros_like(a)
    h, w = a.shape
    out[max(0, -dr):h - max(0, dr), max(0, -dc):w - max(0, dc)] = \
        a[max(0, dr):h - max(0, -dr), max(0, dc):w - max(0, -dc)]
    return out


@dataclass
class CostGraph:
    forward: csr_matrix      # i -> j yürüme süresi
    params: CostParams
    shape: tuple[int, int]
    _backward: csr_matrix | None = None

    @property
    def backward(self) -> csr_matrix:
        """Ters graf: "bu noktaya nereden kaç dakikada ulaşılır" soruları için."""
        if self._backward is None:
            self._backward = self.forward.T.tocsr()
        return self._backward

    def node(self, row: int, col: int) -> int:
        return row * self.shape[1] + col

    def rowcol(self, node):
        return np.divmod(node, self.shape[1])

    def travel_times(self, source: int, reverse: bool = False, limit: float = np.inf,
                     predecessors: bool = False):
        g = self.backward if reverse else self.forward
        return dijkstra(g, directed=True, indices=source, limit=limit,
                        return_predecessors=predecessors)


def build_graph(region: Region, params: CostParams) -> CostGraph:
    elev = region.elevation
    h, w = elev.shape
    res = region.cell_size
    damage = None
    if params.use_damage:
        from .vehicle import damage_layers

        damage = damage_layers(region)
    factor = surface_factor(region.landcover, region.paths, params, damage)
    passable = (factor > 0) & np.isfinite(elev)
    max_grad = np.tan(np.radians(params.max_slope_deg))
    directional = params.model == "arazi"
    ids = np.arange(h * w, dtype=np.int32).reshape(h, w)

    src_all, dst_all, cost_all = [], [], []
    for dr, dc in NEIGHBORS:
        # Kaynak pikseller: komşusu ızgaranın içinde kalanlar
        rs = slice(max(0, -dr), h - max(0, dr))
        cs = slice(max(0, -dc), w - max(0, dc))
        rt = slice(max(0, dr), h - max(0, -dr))
        ct = slice(max(0, dc), w - max(0, -dc))
        dist = res * np.hypot(dr, dc)
        grad = (elev[rt, ct] - elev[rs, cs]) / dist
        ok = passable[rs, cs] & passable[rt, ct] & (np.abs(grad) <= max_grad)
        surface = 0.5 * (factor[rs, cs] + factor[rt, ct])
        if abs(dr) + abs(dc) == 3:
            # At hamlesi arada kalan iki pikselin üzerinden geçer: onlar da geçilebilir olmalı
            # ve zemin katsayısına dahil edilmeli (ince bir dereyi "atlamasın" diye).
            sr, sc = int(np.sign(dr)), int(np.sign(dc))
            m1, m2 = ((sr, 0), (sr, dc)) if abs(dr) == 2 else ((0, sc), (dr, sc))
            for mr, mc in (m1, m2):
                ok &= _shift(passable, mr, mc)[rs, cs]
                surface = surface + 0.5 * _shift(factor, mr, mc)[rs, cs]
            surface = surface / 2.0
        speed_ms = tobler_kmh(grad, directional) / 3.6
        speed_ms *= surface * params.speed_factor
        with np.errstate(divide="ignore"):
            cost = dist / speed_ms
        src_all.append(ids[rs, cs][ok])
        dst_all.append(ids[rt, ct][ok])
        cost_all.append(cost[ok])

    graph = csr_matrix(
        (np.concatenate(cost_all), (np.concatenate(src_all), np.concatenate(dst_all))),
        shape=(h * w, h * w),
    )
    return CostGraph(graph, params, (h, w))


class GraphCache:
    """Son kullanılan birkaç parametre seti için grafı bellekte tutar (her biri ~100 MB)."""

    def __init__(self, region: Region, size: int = 3):
        self.region, self.size = region, size
        self._items: OrderedDict[CostParams, CostGraph] = OrderedDict()
        self._lock = Lock()

    def get(self, params: CostParams) -> CostGraph:
        key = params.normalized()
        with self._lock:
            if key in self._items:
                self._items.move_to_end(key)
                return self._items[key]
        graph = build_graph(self.region, key)
        with self._lock:
            self._items[key] = graph
            while len(self._items) > self.size:
                self._items.popitem(last=False)
        return graph
