import numpy as np
import pytest

from app.costmodel import CostParams, surface_factor, tobler_kmh


def test_tobler_directional_peak_and_asymmetry():
    flat, down, up = tobler_kmh(np.array([0.0, -0.05, 0.2]), directional=True)
    assert flat == pytest.approx(5.04, abs=0.01)
    assert down == pytest.approx(6.0)
    assert up < flat
    # Aynı eğimde inmek çıkmaktan hızlı
    assert tobler_kmh(np.array(-0.2), True) > tobler_kmh(np.array(0.2), True)


def test_tobler_isotropic_is_symmetric():
    assert tobler_kmh(np.array(-0.2), False) == tobler_kmh(np.array(0.2), False)


def test_surface_factor_models():
    lc = np.array([[10, 50, 80]], dtype=np.uint8)
    paths = np.array([[0, 1, 1]], dtype=np.uint8)
    tob = surface_factor(lc, paths, CostParams(model="tobler"))
    assert tob.tolist() == [[1.0, 1.0, 0.0]]
    ar = surface_factor(lc, paths, CostParams(model="arazi", rubble_factor=0.5))
    assert ar[0, 0] < 1.0                 # orman yavaşlatır
    assert ar[0, 1] == pytest.approx(0.7)  # yapılaşmış alandaki yol: enkaz etkisi
    assert ar[0, 2] == 1.0                # sudaki yol = köprü, geçilebilir


def test_params_validation():
    with pytest.raises(ValueError):
        CostParams(model="yok").normalized()
    assert CostParams(speed_factor=0.8333).normalized().speed_factor == 0.83
