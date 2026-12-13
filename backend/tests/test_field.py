"""Saha özellikleri: iniş alanı, çoklu gözcü, kayıp kişi olasılığı, GPS izi."""
import numpy as np
import pytest
from pyproj import CRS
from rasterio.transform import from_origin

from app.analysis import AnalysisError
from app.costmodel import CostParams
from app.coverage import place_observers
from app.hlz import HLZParams, find_hlz
from app.lpb import PROFILES, fit_lognormal, probability_map, sectors
from app.region import Region
from app.routing import find_route
from app.track import compare_track


def _region(elev, lc=None):
    n = elev.shape[0]
    lc = np.full(elev.shape, 30, np.uint8) if lc is None else lc
    return Region({}, elev.astype(float), lc, np.zeros(elev.shape, np.uint8),
                  from_origin(500000, 4000000, 30, 30), CRS.from_epsg(32637))


# ---------------------------------------------------------------- HLZ
def test_hlz_finds_flat_open_area_and_rejects_forest_and_slope():
    n = 30
    elev = np.zeros((n, n))
    elev[:, 20:] = np.arange(10)[None, :] * 15      # sağ taraf dik yamaç (~26°)
    lc = np.full((n, n), 30, np.uint8)
    lc[:, :8] = 10                                  # sol taraf orman
    reg = _region(elev, lc)
    mask, cands = find_hlz(reg, HLZParams(max_slope_deg=7, size=2, obstacle_buffer=1))
    assert cands
    assert not mask[:, :9].any()                    # orman + 1 piksel pay
    assert not mask[:, 21:].any()                   # dik yamaç
    assert mask[:, 12:18].any()
    assert all(c["mean_slope_deg"] <= 7 for c in cands)


def test_hlz_minimum_size_removes_single_cells():
    lc = np.full((20, 20), 10, np.uint8)
    lc[5, 5] = 30                                   # ormanda tek açık piksel
    lc[10:14, 10:14] = 30                           # 4x4 açıklık
    mask, cands = find_hlz(_region(np.zeros((20, 20)), lc), HLZParams(size=2, obstacle_buffer=0))
    assert not mask[5, 5]
    assert mask[10:14, 10:14].all()
    assert len(cands) == 1 and cands[0]["area_m2"] == 16 * 900


def test_hlz_radius_limits_search(region, center):
    _, all_c = find_hlz(region, HLZParams(limit=500))
    _, near = find_hlz(region, HLZParams(limit=500), center, 1500)
    assert len(near) <= len(all_c)


# ---------------------------------------------------------------- çoklu gözcü
def test_coverage_two_valleys_need_two_observers():
    """Ortadaki sırt iki vadiyi ayırıyor: tek gözcü ikisini birden göremez."""
    n = 61
    elev = np.zeros((n, n))
    elev[:, 30] = 200                               # sırt
    elev[30, 10] = elev[30, 50] = 40                # her vadide bir tepe
    reg = _region(elev)
    target = np.ones((n, n), bool)
    target[:, 30] = False
    lon, lat = reg.rowcol_to_lonlat(30, 30)
    _, one, s1 = place_observers(reg, target, 1, observer_h=2, target_h=1.7, radius_m=2000)
    _, two, s2 = place_observers(reg, target, 2, observer_h=2, target_h=1.7, radius_m=2000)
    assert s2["covered_percent"] > s1["covered_percent"]
    assert two[1]["cumulative_percent"] == s2["covered_percent"]
    assert two[0]["gain_percent"] >= two[1]["gain_percent"]   # açgözlü: azalan kazanç


def test_coverage_empty_target_raises(region):
    with pytest.raises(AnalysisError):
        place_observers(region, np.zeros(region.shape, bool), 2, 10, 1.7, 3000)


# ---------------------------------------------------------------- kayıp kişi olasılığı
def test_lognormal_fit_recovers_median():
    mu, sigma = fit_lognormal([1.0, 2.9, 5.1, 12.0])
    assert np.exp(mu) == pytest.approx(2.9, rel=0.25)
    assert sigma > 0


@pytest.mark.parametrize("bad", [[1, 2, 3], [3, 2, 1, 0.5], [0, 1, 2, 3]])
def test_lognormal_rejects_bad_quantiles(bad):
    with pytest.raises(AnalysisError):
        fit_lognormal(bad)


@pytest.mark.parametrize("mode", ["mesafe", "arazi"])
def test_probability_sums_to_one_and_sectors_cover_mass(region, graphs, center, mode):
    g = graphs.get(CostParams()) if mode == "arazi" else None
    prob, stats = probability_map(region, g, center, PROFILES["demans"]["quantiles_km"], mode)
    assert prob.sum() == pytest.approx(1.0)
    assert (prob >= 0).all()
    labels, secs = sectors(region, prob, 4)
    assert 1 <= len(secs) <= 4
    assert sum(s["poa_percent"] for s in secs) == pytest.approx(95, abs=1.5)
    assert [s["priority"] for s in secs] == list(range(1, len(secs) + 1))
    dens = [s["density_percent_per_km2"] for s in secs]
    assert dens == sorted(dens, reverse=True)


def test_probability_terrain_mode_penalizes_uphill(region, graphs):
    """Arazi modunda, aynı kuş uçuşu mesafede tepeye doğru olasılık daha düşük olmalı."""
    rows, cols = region.shape
    ipp_rc = (int(rows * 0.4), int(cols * 0.10))          # büyük tepenin batı eteği
    ipp = tuple(float(v) for v in region.rowcol_to_lonlat(*ipp_rc))
    q = PROFILES["yuruyucu"]["quantiles_km"]
    p_dist, _ = probability_map(region, None, ipp, q, "mesafe")
    p_terr, _ = probability_map(region, graphs.get(CostParams()), ipp, q, "arazi")
    top = (int(rows * 0.4), int(cols * 0.35))
    # Tepenin olasılığı arazi modunda, mesafe moduna göre daha düşük
    assert p_terr[top] < p_dist[top]


def test_probability_outside(region, graphs):
    with pytest.raises(AnalysisError):
        probability_map(region, None, (30.0, 40.0), [1, 2, 3, 4], "mesafe")


# ---------------------------------------------------------------- GPS izi
def test_track_compare_against_planned_route(region, graphs, center):
    g = graphs.get(CostParams())
    lon, lat = center
    planned = find_route(region, g, [[lon - 0.02, lat], [lon + 0.02, lat + 0.01]])
    track = planned.coordinates[::3]
    times = [i * 60.0 for i in range(len(track))]
    out = compare_track(region, track, times, planned, g)
    assert out["deviation"]["within_60m_percent"] > 95
    assert out["model_duration_s"] > 0
    assert out["actual_duration_s"] == times[-1]
    assert out["actual_to_model_ratio"] == pytest.approx(times[-1] / out["model_duration_s"], rel=1e-3)


def test_track_outside_region_raises(region, graphs):
    with pytest.raises(AnalysisError):
        compare_track(region, [[30.0, 40.0], [30.01, 40.01]], None, None, graphs.get(CostParams()))
