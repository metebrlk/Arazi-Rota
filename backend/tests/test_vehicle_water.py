"""Araç/karışık rota, su sürüklenmesi ve hava verisi ayrıştırıcıları."""
from datetime import datetime

import numpy as np
import pytest

from app.costmodel import CostParams
from app.vehicle import (VEHICLES, VehicleError, VehicleGraphCache, drivable_mask, plan, reach_times,
                         road_raster)
from app.water import (DriftParams, downstream_path, flood_scale, hydrology, simulate, snap_to_channel,
                       summarize)
from app.weather import parse_discharge, parse_weather, rational_discharge, water_temp_from_air


@pytest.fixture(scope="module")
def vgraphs(region):
    return VehicleGraphCache(region)


def _cell_lonlat(region, r, c):
    lon, lat = region.rowcol_to_lonlat(r, c)
    return [float(lon), float(lat)]


# ------------------------------------------------------------------ araç
def test_road_raster_from_paths(region):
    roads = road_raster(region)
    # Demo bölgede GeoJSON yok: paths.tif'ten türetilir (1 -> tali yol, 3 -> patika)
    assert set(np.unique(roads)) <= {0, 3, 5, 6}
    assert (roads == 3).any() and (roads == 6).any()


def test_car_only_uses_roads(region, vgraphs):
    car = vgraphs.get("binek", False, 1.0)
    mask = drivable_mask(car)
    roads = road_raster(region)
    assert mask.any()
    assert not mask[roads == 0].any()          # binek yol dışına çıkmaz
    assert not mask[roads == 6].any()          # patikaya giremez


def test_offroad_4x4_reaches_more(vgraphs):
    a = drivable_mask(vgraphs.get("4x4", False, 1.0)).sum()
    b = drivable_mask(vgraphs.get("4x4", True, 1.0)).sum()
    assert b > a


def test_mixed_route_splits_car_and_walk(region, graphs, vgraphs):
    h, w = region.shape
    col = int(w * 0.5)                          # kuzey-güney yolu
    start = _cell_lonlat(region, 10, col)
    end = _cell_lonlat(region, int(h * 0.3), int(w * 0.85))   # yoldan uzak çayır
    res = plan(region, "karisik", [start, end], vgraphs.get("binek", False, 1.0), graphs.get(CostParams()))
    s = res["summary"]
    assert s["car_m"] > 0 and s["walk_m"] > 0
    assert s["park"] is not None
    kinds = [f["properties"]["kind"] for f in res["segments"]]
    assert kinds == ["arac", "yaya"]
    # Araçlı karışık rota, tamamen yürümekten hızlı olmalı
    walk_only = plan(region, "karisik", [start, end], vgraphs.get("binek", False, 1.0),
                     graphs.get(CostParams()), park_point=start)
    assert s["total_s"] <= walk_only["summary"]["total_s"] + 1


def test_mixed_route_with_zero_park_time(region, graphs, vgraphs):
    """Park süresi 0 iken de araçtan yürüyüşe geçilebilmeli ve park yeri değişmemeli."""
    h, w = region.shape
    points = [_cell_lonlat(region, 10, int(w * 0.5)), _cell_lonlat(region, int(h * 0.3), int(w * 0.85))]
    car, walk = vgraphs.get("binek", False, 1.0), graphs.get(CostParams())
    zero = plan(region, "karisik", points, car, walk, park_s=0)["summary"]
    two_min = plan(region, "karisik", points, car, walk, park_s=120)["summary"]
    assert zero["park"] == two_min["park"]
    assert abs(two_min["total_s"] - zero["total_s"] - 120) < 1


def test_car_mode_snaps_to_road(region, vgraphs):
    h, w = region.shape
    col = int(w * 0.5)
    res = plan(region, "arac", [_cell_lonlat(region, 10, col + 3), _cell_lonlat(region, h - 10, col)],
               vgraphs.get("binek", False, 1.0), None)
    assert res["snaps"][0]["moved_m"] == pytest.approx(90, abs=1)
    assert res["summary"]["walk_m"] == 0


def test_unknown_vehicle(vgraphs):
    with pytest.raises(VehicleError):
        vgraphs.get("tank", False, 1.0)


def test_vehicle_reach(region, graphs, vgraphs):
    h, w = region.shape
    p = _cell_lonlat(region, h // 2, w // 2)
    car = reach_times(region, "arac", p, 10, vgraphs.get("binek", False, 1.0), None)
    mixed = reach_times(region, "karisik", p, 10, vgraphs.get("binek", False, 1.0), graphs.get(CostParams()))
    assert np.isfinite(mixed).sum() > np.isfinite(car).sum()
    assert np.nanmax(mixed) <= 10


def test_vehicle_profiles_sane():
    for v in VEHICLES.values():
        assert all(0 < g < 1 for g in v.max_grade.values())
        assert max(v.speed_kmh.values()) <= 90


# ------------------------------------------------------------------ su
@pytest.fixture(scope="module")
def river(region):
    hy = hydrology(region)
    i = np.unravel_index(np.argmax(np.where(hy.area_km2 < hy.area_km2.max() * 0.3, hy.area_km2, 0)), region.shape)
    node, _ = snap_to_channel(region, hy, _cell_lonlat(region, *i))
    return downstream_path(region, hy, node)


def test_hydrology_drains_to_edge(region):
    hy = hydrology(region)
    assert hy.channel.any()
    # Her hücre sonunda bölge dışına akar: alan toplamı = bölge alanı
    outlets = hy.receiver == -1
    total = hy.area_km2.ravel()[outlets].sum()
    assert total == pytest.approx(region.shape[0] * region.shape[1] * region.cell_size ** 2 / 1e6)


def test_path_goes_downhill_overall(region, river):
    assert river.s[-1] > 0
    z = region.elevation.ravel()[river.nodes]
    # Çukur doldurma (priority-flood) küçük eşiklerden geçebilir; genel eğilim aşağı doğru
    assert z[-1] <= z[0] + 5
    assert np.all(np.diff(river.area_km2) >= -1e-9)   # aşağı indikçe havza büyür


def test_drift_monotonic_and_floating_faster(river):
    sunk = summarize(river, simulate(river, DriftParams([20], floating=False, particles=500)))
    floating = summarize(river, simulate(river, DriftParams([20], floating=True, particles=500)))
    med = [r["median_km"] for r in sunk]
    assert med == sorted(med)
    assert floating[0]["median_km"] > sunk[0]["median_km"]
    for r in sunk:
        cells_p = sum(c[2] for c in r["cells"])
        assert cells_p + r["exited"] == pytest.approx(1, abs=1e-6)


def test_more_discharge_goes_further(river):
    lo = summarize(river, simulate(river, DriftParams([2], floating=True, particles=500, hours=(0.25,))))
    hi = summarize(river, simulate(river, DriftParams([200], floating=True, particles=500, hours=(0.25,))))
    assert hi[0]["median_km"] > lo[0]["median_km"]


def test_flood_scale():
    assert flood_scale(10) == pytest.approx(1)
    assert flood_scale(500) == 0.15
    assert flood_scale(0.1) == 1.3


# ------------------------------------------------------------------ hava
def test_parse_discharge():
    d = {"daily": {"time": ["2026-02-01", "2026-02-02"], "river_discharge": [12.345, None]}}
    assert parse_discharge(d) == [{"date": "2026-02-01", "q": 12.35}, {"date": "2026-02-02", "q": None}]


def test_parse_weather():
    times = [f"2026-02-0{d}T{h:02d}:00" for d in (1, 2, 3) for h in range(24)]
    data = {"hourly": {"time": times, "precipitation": [1.0] * len(times), "temperature_2m": [10.0] * len(times)}}
    w = parse_weather(data, datetime(2026, 2, 2, 12))
    assert w["precip_24h_before_mm"] == 24
    assert w["precip_72h_before_mm"] == 36
    assert w["max_6h_intensity_mm_h"] == 1
    assert w["water_temp_estimate_c"] == 10


def test_rational_and_temp():
    assert rational_discharge(10, 10, c=0.3, base_l_s_km2=0) == pytest.approx(8.34)
    assert water_temp_from_air(-10) == 2
    assert water_temp_from_air(None) is None


# ------------------------------------------------------------------ hasar verisi ve deniz
def test_damage_layers_slow_roads(region_dir, tmp_path):
    import json
    import shutil

    from app.region import load_region
    from app.vehicle import build_vehicle_graph, cell_speed, damage_layers

    d = tmp_path / "dmg"
    shutil.copytree(region_dir, d)
    reg = load_region(d)
    h, w = reg.shape
    col = int(w * 0.5)
    lon, lat = _cell_lonlat(reg, h // 2, col + 1)
    blon, blat = _cell_lonlat(reg, h // 4, col)
    (d / "damage_emsr648.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
         "properties": {"grade": "Destroyed"}},
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [blon, blat]},
         "properties": {"kind": "road", "grade": "Destroyed"}},
    ]}))
    grade, blocked, covered = damage_layers(reg)
    assert grade[h // 2, col] == 3          # 30 m çevreye yayıldı
    assert blocked[h // 4, col]
    v0, _ = cell_speed(reg, VEHICLES["binek"], False, 1.0, False)
    v1, _ = cell_speed(reg, VEHICLES["binek"], False, 1.0, True)
    assert v1[h // 2, col] == pytest.approx(v0[h // 2, col] * 0.2)
    assert v1[h // 4, col] == 0
    # Kapalı yol kuzey-güney bağlantısını keser
    g = build_vehicle_graph(reg, VEHICLES["binek"], use_damage=True)
    assert not drivable_mask(g)[h // 4, col]


def test_sea_drift_on_synthetic_coast(region):
    from app.coast import SeaParams, simulate_sea, summarize_sea

    # Demo bölgede deniz yok: göl hücrelerini değil, doğrudan maske üzerinden sınarız
    sea = np.zeros(region.shape, bool)
    sea[:, : region.shape[1] // 2] = True
    object.__setattr__(region, "_sea", sea)
    try:
        start = (region.shape[0] // 2, region.shape[1] // 4)
        east = summarize_sea(region, simulate_sea(region, start, SeaParams([0.3], [90], [0], [0], particles=300,
                                                                            hours=(1, 24))))
        assert east[0]["median_km"] == pytest.approx(1.08, abs=0.4)   # 0.3 m/s · 1 sa ≈ 1.1 km
        assert east[-1]["beached"] > 0.5                                 # doğudaki kıyıya vurur
        sunk = summarize_sea(region, simulate_sea(region, start, SeaParams([0.3], [90], [0], [0], floating=False,
                                                                            water_temp_c=2, particles=100, hours=(6,))))
        assert sunk[0]["sunk"] == 1.0
    finally:
        object.__delattr__(region, "_sea")


def test_parse_marine_units():
    from app.weather import parse_marine

    t = ["2026-03-01T00:00", "2026-03-01T01:00"]
    m = {"hourly": {"time": t, "ocean_current_velocity": [3.6, None], "ocean_current_direction": [90, 100]},
         "hourly_units": {"ocean_current_velocity": "km/h"}}
    w = {"hourly": {"time": t, "wind_speed_10m": [5, 6], "wind_direction_10m": [200, 210]},
         "hourly_units": {"wind_speed_10m": "m/s"}}
    out = parse_marine(m, w, datetime(2026, 3, 1, 0), hours=2)
    assert out["current_ms"] == [1.0, 1.0]
    assert out["wind_dir"] == [200, 210]
