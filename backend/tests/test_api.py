import pytest
from fastapi.testclient import TestClient

from conftest import CENTER


@pytest.fixture
def client(demo_dem, monkeypatch):
    from app import config, main

    monkeypatch.setattr(config, "DEM_PATH", demo_dem)
    main.get_terrain.cache_clear()
    return TestClient(main.app)


def _body():
    lon, lat = CENTER
    return {"start": [lon - 0.02, lat], "end": [lon + 0.02, lat + 0.01]}


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_coords(client):
    r = client.get("/api/coords", params={"lat": 39.92, "lon": 32.85}).json()
    assert r["mgrs"].startswith("36S")
    assert client.get("/api/coords", params={"mgrs": "foo"}).status_code == 400


def test_route_geojson(client):
    r = client.post("/api/route", json=_body())
    assert r.status_code == 200
    data = r.json()
    assert data["geometry"]["type"] == "LineString"
    assert data["properties"]["distance_m"] > 0


def test_route_gpx(client):
    r = client.post("/api/route.gpx", json=_body())
    assert r.status_code == 200
    assert "<trkpt" in r.text


def test_route_outside(client):
    body = {"start": [30.0, 40.0], "end": list(CENTER)}
    assert client.post("/api/route", json=body).status_code == 422
