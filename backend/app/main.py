"""FastAPI uygulaması: HTTP uç noktaları."""
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .coords import from_mgrs, to_mgrs
from .gpx import route_to_gpx
from .routing import RouteError, find_route
from .terrain import Terrain, load_terrain

app = FastAPI(title="Arazi Rota", version="0.1.0")


@lru_cache
def get_terrain() -> Terrain:
    if not config.DEM_PATH.exists():
        raise HTTPException(
            503,
            f"Yükseklik verisi yok: {config.DEM_PATH}. "
            "Önce 'python scripts/make_demo_dem.py' çalıştırın.",
        )
    return load_terrain(config.DEM_PATH)


class RouteRequest(BaseModel):
    start: tuple[float, float] = Field(description="[boylam, enlem]")
    end: tuple[float, float] = Field(description="[boylam, enlem]")
    max_slope_deg: float = Field(40.0, gt=0, le=90)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "dem_loaded": config.DEM_PATH.exists()}


@app.get("/api/coords")
def coords(lat: float | None = None, lon: float | None = None, mgrs: str | None = None) -> dict:
    """Enlem/boylam verilirse MGRS'ye, MGRS verilirse enlem/boylama çevirir."""
    try:
        if mgrs:
            lat, lon = from_mgrs(mgrs)
        elif lat is None or lon is None:
            raise HTTPException(400, "lat ve lon ya da mgrs parametresi gerekli")
        return {"lat": lat, "lon": lon, "mgrs": to_mgrs(lat, lon)}
    except HTTPException:
        raise
    except Exception as exc:  # mgrs kütüphanesi hatalı girdide genel hata fırlatıyor
        raise HTTPException(400, f"Geçersiz koordinat: {exc}") from exc


def _route(req: RouteRequest):
    try:
        return find_route(get_terrain(), req.start, req.end, req.max_slope_deg)
    except RouteError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/route")
def route(req: RouteRequest) -> dict:
    r = _route(req)
    # GeoJSON Feature olarak döndürüyoruz; MapLibre doğrudan çizebiliyor.
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": r.coordinates},
        "properties": {
            "distance_m": round(r.distance_m, 1),
            "duration_s": round(r.duration_s, 1),
            "elevations": [round(e, 1) for e in r.elevations],
        },
    }


@app.post("/api/route.gpx")
def route_gpx(req: RouteRequest) -> Response:
    xml = route_to_gpx(_route(req))
    return Response(
        xml,
        media_type="application/gpx+xml",
        headers={"Content-Disposition": 'attachment; filename="rota.gpx"'},
    )


# Ön yüzü aynı sunucudan servis et (en sonda olmalı, yoksa /api yollarını ezer)
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
