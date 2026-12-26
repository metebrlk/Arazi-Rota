"""FastAPI uygulaması: HTTP uç noktaları."""
import base64
from datetime import datetime
from functools import lru_cache

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import config
from .analysis import AnalysisError, reach_summary, reachability, viewshed
from .vehicle import VEHICLES, damage_layers, VehicleError, VehicleGraphCache, plan, reach_times
from .water import (DriftParams, WaterError, downstream_path, hydrology, simulate, snap_to_channel,
                    summarize)
from .coast import CoastError, sea_mask, SeaParams, has_sea, simulate_sea, snap_to_sea, summarize_sea
from .weather import fetch_conditions, fetch_marine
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
        self.vgraphs = VehicleGraphCache(region)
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
    use_damage: bool = Field(False, description="EMSR648 deprem hasar verisini kullan (varsa)")

    def cost(self, **override) -> CostParams:
        data = self.model_dump() | override
        if data["model"] not in MODELS:
            raise HTTPException(400, f"model şunlardan biri olmalı: {', '.join(MODELS)}")
        return CostParams(**data)


class RouteRequest(BaseModel):
    points: list[LonLat] = Field(min_length=2, max_length=25, description="[[boylam, enlem], ...]")
    params: Params = Params()


class Travel(BaseModel):
    """Ulaşım modu: yaya, sadece araç, araç + yürüyüş."""
    mode: str = Field("yaya", pattern="^(yaya|arac|karisik)$")
    vehicle: str = Field("binek", description="binek | 4x4 | motosiklet")
    offroad: bool = Field(False, description="4x4 / motosiklet yol dışına çıkabilir")
    park_point: LonLat | None = Field(None, description="Aracın bırakıldığı bilinen yer (karışık mod)")
    park_minutes: float = Field(2, ge=0, le=60)


class ReachRequest(BaseModel):
    point: LonLat
    minutes: float = Field(60, gt=0, le=600)
    direction: str = Field("from", pattern="^(from|to)$")
    params: Params = Params()
    travel: Travel = Travel()


class MultiRouteRequest(BaseModel):
    points: list[LonLat] = Field(min_length=2, max_length=25)
    params: Params = Params()
    travel: Travel = Travel(mode="karisik")


class SeaDriftRequest(BaseModel):
    point: LonLat
    current_ms: list[float] = Field([0.15], min_length=1, max_length=200, description="saatlik seri, m/s")
    current_dir: list[float] = Field([0.0], min_length=1, max_length=200, description="akıntının gittiği yön (°)")
    wind_ms: list[float] = Field([4.0], min_length=1, max_length=200)
    wind_dir: list[float] = Field([225.0], min_length=1, max_length=200, description="rüzgârın geldiği yön (°)")
    floating: bool = True
    water_temp_c: float = Field(18, ge=0, le=35)
    hours: list[float] = Field([1, 6, 24, 72], min_length=1, max_length=6)


class DriftRequest(BaseModel):
    point: LonLat
    discharge: list[float] = Field([20.0], min_length=1, max_length=10,
                                   description="m³/s; günlük seri, ilk değer düşme günü")
    floating: bool = Field(False, description="Canlı / can yelekli: yüzeyde kalır")
    water_temp_c: float = Field(12, ge=0, le=35)
    hours: list[float] = Field([1, 6, 24, 72], min_length=1, max_length=6)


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
        "has_sea": has_sea(r),
        "has_damage": damage_layers(r) is not None,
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


@app.get("/api/vehicles")
def vehicles() -> dict:
    return {k: {"name": v.name, "offroad": bool(v.offroad_kmh), "speed_kmh": v.speed_kmh,
                "max_grade": v.max_grade, "offroad_grade": v.offroad_grade} for k, v in VEHICLES.items()}


@app.post("/api/route/multi")
def route_multi(req: MultiRouteRequest) -> dict:
    """Araçla ya da araç + yürüyüşle rota. Yaya modu için /api/route kullanılır."""
    s = state()
    t = req.travel
    if t.mode == "yaya":
        raise HTTPException(400, "yaya modu için /api/route kullanın")
    try:
        car = s.vgraphs.get(t.vehicle, t.offroad, req.params.rubble_factor, req.params.use_damage)
        walk = s.graphs.get(req.params.cost()) if t.mode == "karisik" else None
        return plan(s.region, t.mode, list(req.points), car, walk,
                    park_point=t.park_point, park_s=t.park_minutes * 60)
    except VehicleError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/reachability")
def reach(req: ReachRequest) -> dict:
    s = state()
    t = req.travel
    try:
        if t.mode == "yaya":
            t_min, contours, stats = reachability(
                s.region, s.graphs.get(req.params.cost()), req.point, req.minutes, req.direction)
        else:
            if req.direction == "to":
                raise HTTPException(400, "araçlı modda sadece 'bu noktadan' yönü destekleniyor")
            car = s.vgraphs.get(t.vehicle, t.offroad, req.params.rubble_factor, req.params.use_damage)
            walk = s.graphs.get(req.params.cost()) if t.mode == "karisik" else None
            t_min = reach_times(s.region, t.mode, req.point, req.minutes, car, walk, t.park_minutes * 60)
            contours, stats = reach_summary(s.region, t_min, req.minutes)
    except (AnalysisError, VehicleError) as exc:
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


# ---------------------------------------------------------------- su: sürüklenme
def _river(point):
    s = state()
    hy = hydrology(s.region)
    try:
        node, moved = snap_to_channel(s.region, hy, point)
    except WaterError as exc:
        raise HTTPException(422, str(exc)) from exc
    return s, hy, node, moved


@app.get("/api/water/info")
def water_info(lon: float, lat: float) -> dict:
    """Tıklanan noktanın en yakın akarsuyu: havza alanı ve yerel eğim."""
    s, hy, node, moved = _river((lon, lat))
    path = downstream_path(s.region, hy, node)
    return {"snapped_m": round(moved, 1), "area_km2": round(float(path.area_km2[0]), 1),
            "slope": round(float(path.slope[0]), 5), "length_km": round(path.s[-1] / 1000, 2),
            "lon": float(path.lonlat[0, 0]), "lat": float(path.lonlat[0, 1])}


@app.get("/api/water/conditions")
def water_conditions(lon: float, lat: float, time: str | None = None) -> dict:
    """İnternet varsa GloFAS debisi + yağış + hava sıcaklığı. Yoksa errors dolu döner."""
    s, hy, node, _ = _river((lon, lat))
    at = datetime.fromisoformat(time) if time else datetime.now()
    area = float(hy.area_km2.ravel()[node])
    return fetch_conditions(lon, lat, at, area) | {"area_km2": round(area, 1)}


@app.post("/api/water/drift")
def water_drift(req: DriftRequest) -> dict:
    s, hy, node, moved = _river(req.point)
    path = downstream_path(s.region, hy, node)
    sim = simulate(path, DriftParams(req.discharge, req.floating, req.water_temp_c, tuple(req.hours)))
    results = summarize(path, sim)
    for r in results:
        for p in r["points"]:
            p |= {"mgrs": describe(p["lat"], p["lon"])["mgrs"]}
    line = [[round(float(x), 6), round(float(y), 6)] for x, y in path.lonlat]
    return {
        "river": {"type": "Feature", "geometry": {"type": "LineString", "coordinates": line},
                  "properties": {"length_km": round(path.s[-1] / 1000, 2)}},
        "snags": [{"type": sn["type"], "km": round(float(path.s[sn["i"]]) / 1000, 2),
                   "lon": float(path.lonlat[sn["i"], 0]), "lat": float(path.lonlat[sn["i"], 1])}
                  for sn in path.snags],
        "results": results,
        "info": {"snapped_m": round(moved, 1), "area_km2": round(float(path.area_km2[0]), 1),
                 "slope_median": round(float(np.median(path.slope)), 5),
                 "snag_scale": round(sim["snag_scale"], 2),
                 "ends_at_sea": bool(sea_mask(s.region).ravel()[path.nodes[-1]])},
        "limits": [
            "Derinlik (batimetri), dip malzemesi ve gerçek nehir kesiti verisi yok; hız mertebe düzeyinde tahmindir.",
            "Baraj, regülatör ve savaklar yalnız OSM'de kayıtlıysa hesaba katılır.",
            "Kollardan katılan debi ihmal edildi.",
            "Takılma olasılıkları ve yüzeye çıkış kuralı kaba değerlerdir, kalibre edilmemiştir.",
            "Sonuç kesin konum değil, öncelikli arama koridorudur.",
        ],
    }


# ---------------------------------------------------------------- deniz: kıyı sürüklenmesi
@app.get("/api/coast/conditions")
def coast_conditions(lon: float, lat: float, time: str | None = None) -> dict:
    at = datetime.fromisoformat(time) if time else datetime.now()
    return fetch_marine(lon, lat, at)


@app.post("/api/coast/drift")
def coast_drift(req: SeaDriftRequest) -> dict:
    s = state()
    try:
        r0, c0, moved = snap_to_sea(s.region, req.point)
    except CoastError as exc:
        raise HTTPException(422, str(exc)) from exc
    sim = simulate_sea(s.region, (r0, c0), SeaParams(req.current_ms, req.current_dir, req.wind_ms, req.wind_dir,
                                                     req.floating, req.water_temp_c, tuple(req.hours)))
    results = summarize_sea(s.region, sim)
    for r in results:
        for p in r["points"]:
            p["mgrs"] = describe(p["lat"], p["lon"])["mgrs"]
    lon, lat = s.region.rowcol_to_lonlat(r0, c0)
    return {"start": [float(lon), float(lat)], "snapped_m": round(moved, 1), "results": results,
            "limits": [
                "Akıntı ve rüzgâr tek noktadan alınır, bölge içinde sabit kabul edilir.",
                "Kıyıya yakın akıntı, dalga kırılması, gelgit ve dip akıntısı modelde yok.",
                "Leeway katsayıları suda kişi (PIW) için kaba aralıklardır.",
                "Batmış ceset yüzeye çıkana kadar yerinde kabul edilir.",
                "Sonuç kesin konum değil, öncelikli arama alanıdır.",
            ]}


# Çevrimdışı altlık (prepare_basemap.py ile hazırlandıysa): PMTiles dosyası, yazı tipleri, semboller.
# StaticFiles HTTP aralık isteklerini (Range) destekler; PMTiles bunu kullanır.
if (config.DATA_DIR / "basemap").exists():
    app.mount("/basemap", StaticFiles(directory=config.DATA_DIR / "basemap"), name="basemap")

# Ön yüzü aynı sunucudan servis et (en sonda olmalı, yoksa /api yollarını ezer)
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
