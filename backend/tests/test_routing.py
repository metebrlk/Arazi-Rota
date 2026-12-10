import pytest

from app.costmodel import CostParams
from app.routing import RouteError, find_route, route_overlap


def _pts(center, *offsets):
    lon, lat = center
    return [[lon + dx, lat + dy] for dx, dy in offsets]


def test_basic_route(region, graphs, center):
    pts = _pts(center, (-0.02, -0.02), (0.02, 0.02))
    r = find_route(region, graphs.get(CostParams()), pts)
    s = r.stats
    assert s["distance_m"] > 4000
    assert s["duration_s"] == r.cum_time_s[-1] > 0
    assert sum(c["percent"] for c in s["landcover"]) == pytest.approx(100, abs=0.5)
    assert r.coordinates[0] == pytest.approx(pts[0], abs=0.001)
    assert r.coordinates[-1] == pytest.approx(pts[1], abs=0.001)
    assert len(r.cum_distance_m) == len(r.coordinates) == len(r.elevations)


def test_waypoints_are_visited_in_order(region, graphs, center):
    pts = _pts(center, (-0.02, 0), (0, 0.02), (0.02, 0))
    r = find_route(region, graphs.get(CostParams()), pts)
    assert len(r.waypoint_index) == 3
    assert r.waypoint_index[0] == 0 and r.waypoint_index[-1] == len(r.coordinates) - 1
    mid = r.coordinates[r.waypoint_index[1]]
    assert mid == pytest.approx(pts[1], abs=0.001)
    assert r.cum_time_s == sorted(r.cum_time_s)


def test_outside_region_raises(region, graphs, center):
    with pytest.raises(RouteError, match="dışında"):
        find_route(region, graphs.get(CostParams()), [[30.0, 40.0], list(center)])


def test_needs_two_points(region, graphs, center):
    with pytest.raises(RouteError):
        find_route(region, graphs.get(CostParams()), [list(center)])


def test_models_differ_and_overlap_is_percentage(region, graphs, center):
    pts = _pts(center, (-0.025, -0.01), (0.015, -0.01))
    a = find_route(region, graphs.get(CostParams(model="arazi")), pts)
    t = find_route(region, graphs.get(CostParams(model="tobler")), pts)
    ov = route_overlap(region, a, t)
    assert 0 <= ov <= 100
    assert route_overlap(region, a, a) == 100


def test_slower_team_takes_longer(region, graphs, center):
    pts = _pts(center, (-0.02, -0.02), (0.02, 0.02))
    fast = find_route(region, graphs.get(CostParams(speed_factor=1.0)), pts)
    slow = find_route(region, graphs.get(CostParams(speed_factor=0.5)), pts)
    assert slow.stats["duration_s"] == pytest.approx(fast.stats["duration_s"] * 2, rel=0.01)
