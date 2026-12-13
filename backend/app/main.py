"""FastAPI uygulaması: HTTP uç noktaları."""
import base64
from functools import lru_cache

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .analysis import AnalysisError, reachability, viewshed
from .coverage import place_observers
from .hlz import HLZParams, find_hlz
from .lpb import PROFILES, probability_map, sectors
from .track import compare_track
from .coords import describe, parse
from .costmodel import MODELS, CostParams
from .gpx import route_to_gpx
from .graph import GraphCache
from .layers import (SECTOR_COLORS, SLOPE_CLASSES, STATIC_LAYERS, coverage_layer, hlz_layer,
                     probability_layer, reachability_layer, sectors_layer, to_png,
                     viewshed_layer)
from .region import LANDCOVER, PATH_NAMES, Region, load_region, slope_degrees
from .routing import Route, RouteError, find_route, route_overlap

app = FastAPI(title="Arazi Rota", version="0.2.0")

LonLat = tuple[float, float]


# ---------------------------------------------------------------- durum
class State:
    def __init__(self, region: Region):
        self.region = region
        self.graphs = GraphCache(region)
        self.slope = slope_degrees(region.elevation, region.cell_size)


@lru_cache
def state() -> State:
    if not (config.REGION_DIR / "region.json").exists():
        raise HTTPException(
            503,
            f"Bölge verisi bulunamadı: {config.REGION_DIR}. Önce "
            "'python scripts/prepare_region.py regions/antakya.json' çalıştırın.",
        )
    return State(load_region(config.REGION_DIR))


@lru_cache(maxsize=8)
def static_layer_png(name: str) -> bytes:
    return to_png(STATIC_LAYERS[name][1](state().region))


# ---------------------------------------------------------------- istek modelleri
class Params(BaseModel):
    model: str = Field("arazi", description="'arazi' ya da 'tobler'")
    max_slope_deg: float = Field(40.0, gt=5, le=80)
    speed_factor: float = Field(1.0, ge=0.2, le=1.5)
    rubble_factor: float = Field(0.5, ge=0.05, le=1.0)
    use_paths: bool = True

    def cost(self, **override) -> CostParams:
        data = self.model_dump() | override
        if data["model"] not in MODELS:
            raise HTTPException(400, f"model şunlardan biri olmalı: {', '.join(MODELS)}")
        return CostParams(**data)


class RouteRequest(BaseModel):
    points: list[LonLat] = Field(min_length=2, max_length=25, description="[[boylam, enlem], ...]")
    params: Params = Params()


class ReachRequest(BaseModel):
    point: LonLat
    minutes: float = Field(60, gt=0, le=600)
    direction: str = Field("from", pattern="^(from|to)$")
    params: Params = Params()


class ViewshedRequest(BaseModel):
    point: LonLat
    observer_h: float = Field(1.7, ge=0, le=500)
    target_h: float = Field(1.7, ge=0, le=100)
    radius_m: float = Field(5000, ge=200, le=15000)


class ProbabilityRequest(BaseModel):
    point: LonLat
    profile: str = "yuruyucu"
    quantiles_km: list[float] | None = Field(None, description="Özel profil: %25, %50, %75, %95 (km)")
    mode: str = Field("arazi", pattern="^(arazi|mesafe)$")
    sectors: int = Field(6, ge=1, le=10)
    params: Params = Params()


class HLZRequest(BaseModel):
    max_slope_deg: float = Field(7, ge=1, le=15)
    size: int = Field(2, ge=1, le=5)
    obstacle_buffer: int = Field(1, ge=0, le=3)
    center: LonLat | None = None
    radius_m: float | None = Field(None, ge=500, le=30000)
    from_point: LonLat | None = Field(None, description="Ekibin bulunduğu nokta: her alana yürüme süresi")
    limit: int = Field(30, ge=1, le=200)
    params: Params = Params()


class CoverageRequest(BaseModel):
    point: LonLat
    minutes: float | None = Field(None, gt=0, le=600, description="Hedef: bu noktadan X dk yürüme alanı")
    target_radius_m: float = Field(3000, ge=200, le=15000, description="minutes yoksa daire yarıçapı")
    k: int = Field(3, ge=1, le=10)
    observer_h: float = Field(10, ge=0, le=500)
    target_h: float = Field(1.7, ge=0, le=100)
    radius_m: float = Field(6000, ge=500, le=15000)
    fixed: list[LonLat] = []
    params: Params = Params()


class TrackRequest(BaseModel):
    track: list[LonLat] = Field(min_length=2, max_length=50000)
    times: list[float | None] | None = Field(None, description="Unix saniye, track ile aynı uzunlukta")
    route_points: list[LonLat] | None = Field(None, description="Karşılaştırılacak plan rotasının noktaları")
    params: Params = Params()


# ---------------------------------------------------------------- yardımcılar
def _image(rgba: np.ndarray) -> dict:
    return {
        "url": "data:image/png;base64," + base64.b64encode(to_png(rgba)).decode(),
        "coordinates": state().region.corners_lonlat(),
    }


def _route_feature(route: Route, params: CostParams) -> dict:
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": route.coordinates},
        "properties": {
            "model": params.model,
            "params": params.as_dict(),
            "stats": route.stats,
            "profile": {
                "distance_m": route.cum_distance_m,
                "elevation_m": route.elevations,
                "time_s": route.cum_time_s,
            },
            "waypoint_index": route.waypoint_index,
        },
    }


def _route(points, params: CostParams) -> Route:
    s = state()
    try:
        return find_route(s.region, s.graphs.get(params), list(points))
    except RouteError as exc:
        raise HTTPException(422, str(exc)) from exc


# ---------------------------------------------------------------- uç noktalar
@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "region_ready": (config.REGION_DIR / "region.json").exists()}


@app.get("/api/region")
def region_info() -> dict:
    r = state().region
    lons, lats = zip(*r.corners_lonlat())
    return {
        **{k: r.meta.get(k) for k in ("id", "name", "notes", "has_osm", "elevation_range", "resolution_m")},
        "bounds": [min(lons), min(lats), max(lons), max(lats)],
        "center": [sum(lons) / 4, sum(lats) / 4],
        "corners": r.corners_lonlat(),
        "layers": [{"id": k, "name": v[0]} for k, v in STATIC_LAYERS.items()],
        "offline_basemap": (f"/basemap/{r.meta.get('id')}.pmtiles"
                            if (config.DATA_DIR / "basemap" / f"{r.meta.get('id')}.pmtiles").exists() else None),
        "models": list(MODELS),
        "defaults": Params().model_dump(),
        "legend": {
            "landcover": [{"code": k, "name": n, "color": c} for k, (n, c) in LANDCOVER.items()],
            "slope": [{"max_deg": m, "color": c} for m, c in SLOPE_CLASSES],
        },
    }


@app.get("/api/layers/{name}.png")
def layer(name: str) -> Response:
    if name not in STATIC_LAYERS:
        raise HTTPException(404, "böyle bir katman yok")
    return Response(static_layer_png(name), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/point")
def point_info(lon: float, lat: float) -> dict:
    s = state()
    info = describe(lat, lon)
    row, col = s.region.lonlat_to_rowcol(lon, lat)
    if not s.region.contains(row, col):
        return info | {"in_region": False}
    x, y = s.region.lonlat_to_utm(lon, lat)
    lc = int(s.region.landcover[row, col])
    return info | {
        "in_region": True,
        "utm": f"{s.region.crs.utm_zone or ''} {x:.0f}E {y:.0f}N".strip(),
        "elevation_m": round(float(s.region.elevation[row, col]), 1),
        "slope_deg": round(float(s.slope[row, col]), 1),
        "landcover": LANDCOVER.get(lc, ("Bilinmiyor",))[0],
        "surface": PATH_NAMES.get(int(s.region.paths[row, col]), "?"),
    }


@app.get("/api/coords/parse")
def coords_parse(q: str) -> dict:
    try:
        lat, lon = parse(q)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return describe(lat, lon)


@app.post("/api/route")
def route(req: RouteRequest) -> dict:
    params = req.params.cost()
    return _route_feature(_route(req.points, params), params)


@app.post("/api/route/compare")
def route_compare(req: RouteRequest) -> dict:
    """Aynı noktalar için iki modeli karşılaştırır (araştırma kısmının temeli)."""
    results = {m: _route(req.points, req.params.cost(model=m)) for m in MODELS}
    a, b = results["arazi"], results["tobler"]
    return {
        "routes": {m: _route_feature(r, req.params.cost(model=m)) for m, r in results.items()},
        "overlap_percent": route_overlap(state().region, a, b),
        "note": "overlap_percent: tobler rotasının arazi rotasına 60 m'den yakın kısmının yüzdesi",
    }


@app.post("/api/route.gpx")
def route_gpx(req: RouteRequest) -> Response:
    xml = route_to_gpx(_route(req.points, req.params.cost()))
    return Response(xml, media_type="application/gpx+xml",
                    headers={"Content-Disposition": 'attachment; filename="rota.gpx"'})


@app.post("/api/reachability")
def reach(req: ReachRequest) -> dict:
    s = state()
    try:
        t_min, contours, stats = reachability(
            s.region, s.graphs.get(req.params.cost()), req.point, req.minutes, req.direction)
    except AnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"image": _image(reachability_layer(t_min, req.minutes)), "contours": contours,
            "stats": stats}


@app.post("/api/viewshed")
def view(req: ViewshedRequest) -> dict:
    try:
        visible, stats = viewshed(state().region, req.point, req.observer_h, req.target_h, req.radius_m)
    except AnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"image": _image(viewshed_layer(visible)), "stats": stats}


@app.get("/api/lpb/profiles")
def lpb_profiles() -> dict:
    return {k: v for k, v in PROFILES.items()}


@app.post("/api/probability")
def probability(req: ProbabilityRequest) -> dict:
    s = state()
    q = req.quantiles_km
    if q is None:
        if req.profile not in PROFILES:
            raise HTTPException(400, f"profil şunlardan biri olmalı: {', '.join(PROFILES)}")
        q = PROFILES[req.profile]["quantiles_km"]
    try:
        graph = s.graphs.get(req.params.cost()) if req.mode == "arazi" else None
        prob, stats = probability_map(s.region, graph, req.point, q, req.mode)
        labels, secs = sectors(s.region, prob, req.sectors)
    except AnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc
    for rank, sec in enumerate(secs):
        sec["color"] = SECTOR_COLORS[rank % len(SECTOR_COLORS)]
        sec |= describe(sec["lat"], sec["lon"])
    return {
        "image": _image(probability_layer(prob)),
        "sectors_image": _image(sectors_layer(labels, [x["id"] for x in secs])),
        "sectors": secs, "stats": stats | {"quantiles_km": q},
    }


@app.post("/api/hlz")
def hlz(req: HLZRequest) -> dict:
    s = state()
    mask, cands = find_hlz(s.region, HLZParams(req.max_slope_deg, req.size, req.obstacle_buffer, req.limit),
                           req.center, req.radius_m)
    if req.from_point and cands:
        g = s.graphs.get(req.params.cost())
        r0, c0 = s.region.lonlat_to_rowcol(*req.from_point)
        if s.region.contains(r0, c0):
            times = g.travel_times(g.node(r0, c0))
            for c in cands:
                r, cc = s.region.lonlat_to_rowcol(c["lon"], c["lat"])
                t = times[g.node(r, cc)]
                c["walk_min"] = round(float(t) / 60, 1) if np.isfinite(t) else None
            cands.sort(key=lambda c: (c["walk_min"] is None, c["walk_min"] or 0))
            for i, c in enumerate(cands, 1):
                c["rank"] = i
    for c in cands:
        c["landcover_name"] = LANDCOVER.get(c["landcover"], ("?",))[0]
        c["mgrs"] = describe(c["lat"], c["lon"])["mgrs"]
    km2 = float(mask.sum()) * s.region.cell_size ** 2 / 1e6
    return {"image": _image(hlz_layer(mask)), "candidates": cands,
            "stats": {"suitable_km2": round(km2, 2), "count": len(cands)}}


@app.post("/api/coverage")
def coverage(req: CoverageRequest) -> dict:
    s = state()
    r0, c0 = s.region.lonlat_to_rowcol(*req.point)
    if not s.region.contains(r0, c0):
        raise HTTPException(422, "nokta pilot bölgenin dışında")
    if req.minutes:
        try:
            t_min, _, _ = reachability(s.region, s.graphs.get(req.params.cost()), req.point, req.minutes)
        except AnalysisError as exc:
            raise HTTPException(422, str(exc)) from exc
        target = np.isfinite(t_min)
    else:
        h, w = s.region.shape
        yy, xx = np.ogrid[:h, :w]
        target = (yy - r0) ** 2 + (xx - c0) ** 2 <= (req.target_radius_m / s.region.cell_size) ** 2
        target &= s.region.landcover != 80
    try:
        covered, chosen, summary = place_observers(
            s.region, target, req.k, req.observer_h, req.target_h, req.radius_m, fixed=req.fixed)
    except AnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc
    for c in chosen:
        c["mgrs"] = describe(c["lat"], c["lon"])["mgrs"]
    return {"image": _image(coverage_layer(target, covered)), "observers": chosen, "stats": summary}


@app.post("/api/track/compare")
def track_compare(req: TrackRequest) -> dict:
    s = state()
    planned = _route(req.route_points, req.params.cost()) if req.route_points else None
    try:
        return compare_track(s.region, req.track, req.times, planned, s.graphs.get(req.params.cost()))
    except AnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc


# Çevrimdışı altlık (prepare_basemap.py ile hazırlandıysa): PMTiles dosyası, yazı tipleri, semboller.
# StaticFiles HTTP aralık isteklerini (Range) destekler; PMTiles bunu kullanır.
if (config.DATA_DIR / "basemap").exists():
    app.mount("/basemap", StaticFiles(directory=config.DATA_DIR / "basemap"), name="basemap")

# Ön yüzü aynı sunucudan servis et (en sonda olmalı, yoksa /api yollarını ezer)
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
