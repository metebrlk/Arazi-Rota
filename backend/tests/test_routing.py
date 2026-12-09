import numpy as np
import pytest

from app.routing import RouteError, find_route
from app.terrain import load_terrain, tobler_speed_kmh
from conftest import CENTER


def test_tobler_peak_on_slight_downhill():
    speeds = tobler_speed_kmh(np.array([0.0, 2.86, 20.0]))
    assert 4.9 < speeds[0] < 5.1          # düz zemin ~5 km/s
    assert speeds[1] == pytest.approx(6.0, abs=0.05)
    assert speeds[2] < speeds[0]


def test_route_between_two_points(demo_dem):
    terrain = load_terrain(demo_dem)
    lon, lat = CENTER
    start, end = (lon - 0.03, lat - 0.03), (lon + 0.03, lat + 0.03)
    route = find_route(terrain, start, end)
    straight = np.hypot(0.06 * 89_000, 0.06 * 111_000)  # kabaca düz çizgi (m)
    assert len(route.coordinates) > 10
    assert route.distance_m >= straight * 0.9
    assert route.duration_s > 0
    assert route.coordinates[0] == pytest.approx(start, abs=0.001)


def test_point_outside_region(demo_dem):
    terrain = load_terrain(demo_dem)
    with pytest.raises(RouteError):
        find_route(terrain, (30.0, 40.0), CENTER)
