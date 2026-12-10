import numpy as np
import pytest

from app.analysis import AnalysisError, reachability, viewshed
from app.costmodel import CostParams


def test_reachability_grows_with_time(region, graphs, center):
    g = graphs.get(CostParams())
    t30, _, s30 = reachability(region, g, center, 30)
    t60, contours, s60 = reachability(region, g, center, 60)
    assert s60["area_km2"] > s30["area_km2"]
    assert np.nanmax(t60[np.isfinite(t60)]) <= 60
    assert contours["features"]


def test_reachability_from_vs_to_differ_on_slope(region, graphs):
    g = graphs.get(CostParams())
    rows, cols = region.shape
    top = region.rowcol_to_lonlat(int(rows * 0.4), int(cols * 0.35))
    top = (float(top[0]), float(top[1]))
    _, _, frm = reachability(region, g, top, 30, "from")
    _, _, to = reachability(region, g, top, 30, "to")
    # Zirveden inmek, zirveye çıkmaktan kolay: "from" alanı daha büyük olmalı
    assert frm["area_km2"] > to["area_km2"]


def test_reachability_outside(region, graphs):
    with pytest.raises(AnalysisError):
        reachability(region, graphs.get(CostParams()), (30.0, 40.0), 30)


def _flat_region(elev):
    from app.region import Region
    from pyproj import CRS
    from rasterio.transform import from_origin

    n = elev.shape[0]
    return Region({}, elev, np.full((n, n), 30, np.uint8), np.zeros((n, n), np.uint8),
                  from_origin(500000, 4000000, 30, 30), CRS.from_epsg(32637))


def test_viewshed_wall_blocks_view():
    """Ortadaki 50 m'lik duvarın arkası görünmemeli, önü görünmeli."""
    n = 41
    elev = np.zeros((n, n))
    elev[:, 25] = 50
    reg = _flat_region(elev)
    lon, lat = reg.rowcol_to_lonlat(20, 15)
    vis, _ = viewshed(reg, (float(lon), float(lat)), radius_m=600)
    assert vis[20, 20]          # duvarın önü
    assert vis[20, 25]          # duvarın kendisi
    assert not vis[20, 30]      # duvarın arkası


def test_viewshed_cone_apex_sees_slopes():
    """Düz (doğrusal) yamaçlı bir koninin tepesinden bütün yamaçlar görünür."""
    n = 41
    yy, xx = np.mgrid[:n, :n]
    elev = 300 - 10 * np.hypot(yy - 20, xx - 20)
    reg = _flat_region(elev)
    lon, lat = reg.rowcol_to_lonlat(20, 20)
    _, stats = viewshed(reg, (float(lon), float(lat)), radius_m=500)
    assert stats["visible_percent"] > 95


def test_viewshed_higher_observer_sees_more(region, center):
    _, low = viewshed(region, center, observer_h=1.7, radius_m=2500)
    _, high = viewshed(region, center, observer_h=100, radius_m=2500)
    assert high["visible_km2"] >= low["visible_km2"]
    assert high["visible_km2"] > 0


def test_viewshed_flat_terrain_sees_everything():
    reg = _flat_region(np.zeros((41, 41)))
    lon, lat = reg.rowcol_to_lonlat(20, 20)
    _, stats = viewshed(reg, (float(lon), float(lat)), radius_m=500)
    assert stats["visible_percent"] > 99
