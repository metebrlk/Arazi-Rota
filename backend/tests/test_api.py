import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(region_dir):
    from app import config, main

    config.REGION_DIR = region_dir
    main.state.cache_clear()
    main.static_layer_png.cache_clear()
    return TestClient(main.app)


@pytest.fixture
def body(center):
    lon, lat = center
    return {"points": [[lon - 0.02, lat], [lon + 0.02, lat + 0.01]]}


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_region(client):
    r = client.get("/api/region").json()
    assert r["id"] == "demo" and len(r["corners"]) == 4
    assert {l["id"] for l in r["layers"]} >= {"hillshade", "slope", "landcover"}


@pytest.mark.parametrize("name", ["hillshade", "slope", "landcover", "paths"])
def test_layers(client, name):
    r = client.get(f"/api/layers/{name}.png")
    assert r.status_code == 200 and r.content[:4] == b"\x89PNG"


def test_unknown_layer(client):
    assert client.get("/api/layers/yok.png").status_code == 404


def test_point(client, center):
    r = client.get("/api/point", params={"lon": center[0], "lat": center[1]}).json()
    assert r["in_region"] and "elevation_m" in r and r["mgrs"].startswith("37S")
    assert client.get("/api/point", params={"lon": 30, "lat": 40}).json()["in_region"] is False


def test_coords_parse(client):
    assert client.get("/api/coords/parse", params={"q": "37S BA 44711 10147"}).status_code == 200
    assert client.get("/api/coords/parse", params={"q": "abc"}).status_code == 400


def test_route(client, body):
    r = client.post("/api/route", json=body)
    assert r.status_code == 200
    props = r.json()["properties"]
    assert props["stats"]["distance_m"] > 0
    assert len(props["profile"]["elevation_m"]) == len(r.json()["geometry"]["coordinates"])


def test_route_bad_model(client, body):
    assert client.post("/api/route", json=body | {"params": {"model": "yok"}}).status_code == 400


def test_route_compare(client, body):
    r = client.post("/api/route/compare", json=body).json()
    assert set(r["routes"]) == {"arazi", "tobler"}
    assert 0 <= r["overlap_percent"] <= 100


def test_route_gpx(client, body):
    r = client.post("/api/route.gpx", json=body)
    assert r.status_code == 200 and "<trkpt" in r.text and "<wpt" in r.text


def test_route_outside(client, center):
    r = client.post("/api/route", json={"points": [[30.0, 40.0], list(center)]})
    assert r.status_code == 422


def test_reachability(client, center):
    r = client.post("/api/reachability", json={"point": list(center), "minutes": 30})
    assert r.status_code == 200
    data = r.json()
    assert data["image"]["url"].startswith("data:image/png;base64,")
    assert data["stats"]["area_km2"] > 0


def test_viewshed(client, center):
    r = client.post("/api/viewshed", json={"point": list(center), "radius_m": 2000})
    assert r.status_code == 200 and r.json()["stats"]["visible_km2"] > 0


def test_lpb_profiles(client):
    r = client.get("/api/lpb/profiles").json()
    assert "yuruyucu" in r and len(r["yuruyucu"]["quantiles_km"]) == 4


def test_probability_endpoint(client, center):
    r = client.post("/api/probability", json={"point": list(center), "sectors": 3, "mode": "mesafe"})
    assert r.status_code == 200
    d = r.json()
    assert d["sectors"] and "mgrs" in d["sectors"][0] and d["image"]["url"].startswith("data:image/png")
    bad = client.post("/api/probability", json={"point": list(center), "quantiles_km": [3, 2, 1, 0.5]})
    assert bad.status_code == 422


def test_hlz_endpoint(client, center):
    r = client.post("/api/hlz", json={"center": list(center), "radius_m": 3000, "from_point": list(center)})
    assert r.status_code == 200
    assert "suitable_km2" in r.json()["stats"]


def test_coverage_endpoint(client, center):
    r = client.post("/api/coverage", json={"point": list(center), "target_radius_m": 1500, "k": 2,
                                           "radius_m": 3000})
    assert r.status_code == 200
    assert 0 < r.json()["stats"]["covered_percent"] <= 100


def test_track_endpoint(client, center):
    lon, lat = center
    r = client.post("/api/track/compare", json={
        "track": [[lon - 0.01, lat], [lon, lat + 0.005], [lon + 0.01, lat]],
        "route_points": [[lon - 0.01, lat], [lon + 0.01, lat]]})
    assert r.status_code == 200 and "deviation" in r.json()


def test_multi_route_and_water_api(client, center):
    r = client.post("/api/route/multi", json={"points": [list(center), [center[0] + 0.01, center[1] + 0.01]],
                                              "travel": {"mode": "karisik", "vehicle": "4x4", "offroad": True}})
    assert r.status_code == 200, r.text
    assert r.json()["summary"]["total_s"] > 0
    assert client.post("/api/route/multi", json={"points": [list(center)] * 2, "travel": {"mode": "yaya"}}).status_code == 400
    assert client.get("/api/vehicles").json()["binek"]["offroad"] is False
    r = client.post("/api/reachability", json={"point": list(center), "minutes": 10,
                                               "travel": {"mode": "arac", "vehicle": "binek"}})
    assert r.status_code == 200, r.text
    info = client.get("/api/water/info", params={"lon": center[0], "lat": center[1]})
    if info.status_code == 200:
        d = client.post("/api/water/drift", json={"point": [info.json()["lon"], info.json()["lat"]],
                                                  "discharge": [5, 10], "hours": [1, 6]})
        assert d.status_code == 200, d.text
        assert [x["hours"] for x in d.json()["results"]] == [1, 6]
        assert d.json()["limits"]
    assert client.get("/api/layers/waterways.png").status_code == 200
