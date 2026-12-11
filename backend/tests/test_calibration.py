import numpy as np

from app.costmodel import CostParams, surface_factor


def test_custom_landcover_factors_override_defaults():
    lc = np.array([[10, 50, 30]], dtype=np.uint8)
    paths = np.zeros_like(lc)
    p = CostParams(landcover_factors=((10, 0.9), (50, 0.8)))
    f = surface_factor(lc, paths, p)
    assert f.tolist() == [[0.9, 0.8, 0.9]]


def test_custom_factors_are_hashable_cache_keys():
    a = CostParams(landcover_factors=((50, 0.8), (10, 0.9))).normalized()
    b = CostParams(landcover_factors=((10, 0.9), (50, 0.8))).normalized()
    assert a == b and hash(a) == hash(b)
