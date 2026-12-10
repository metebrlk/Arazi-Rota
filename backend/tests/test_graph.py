import numpy as np

from app.costmodel import CostParams
from app.graph import build_graph


def test_uphill_slower_than_downhill(region, graphs, center):
    g = graphs.get(CostParams(model="arazi"))
    # Büyük tepenin zirvesi ve eteği
    rows, cols = region.shape
    top = (int(rows * 0.4), int(cols * 0.35))
    foot = (int(rows * 0.4), int(cols * 0.10))
    t_down = g.travel_times(g.node(*top))[g.node(*foot)]
    t_up = g.travel_times(g.node(*foot))[g.node(*top)]
    assert t_up > t_down * 1.2


def test_isotropic_model_is_symmetric(region, graphs):
    g = graphs.get(CostParams(model="tobler"))
    a, b = g.node(20, 20), g.node(150, 120)
    assert np.isclose(g.travel_times(a)[b], g.travel_times(b)[a])


def test_water_is_blocked(region, graphs):
    g = graphs.get(CostParams())
    water = np.argwhere(region.landcover == 80)[0]
    node = g.node(*water)
    assert g.forward.indptr[node] == g.forward.indptr[node + 1]  # çıkan kenar yok


def test_knight_moves_do_not_jump_over_barrier():
    """Tek piksellik bir su çizgisi at hamlesiyle atlanmamalı."""
    from app.region import Region
    from pyproj import CRS
    from rasterio.transform import from_origin

    n = 9
    lc = np.full((n, n), 30, np.uint8)
    lc[:, 4] = 80
    reg = Region({}, np.zeros((n, n)), lc, np.zeros((n, n), np.uint8),
                 from_origin(500000, 4000000, 30, 30), CRS.from_epsg(32637))
    g = build_graph(reg, CostParams())
    t = g.travel_times(g.node(4, 3))
    assert not np.isfinite(t[g.node(4, 5)])
    assert not np.isfinite(t[g.node(3, 5)])


def test_max_slope_blocks_steep_edges(graphs):
    loose = graphs.get(CostParams(max_slope_deg=60)).forward.nnz
    strict = graphs.get(CostParams(max_slope_deg=10)).forward.nnz
    assert strict < loose
