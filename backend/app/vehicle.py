"""Araçla, yürüyerek ya da ikisi karışık rota (ve ulaşılabilirlik).

Üç mod var:

* "arac": sadece araç. Başlangıç ve bitiş en yakın sürülebilir hücreye taşınır.
* "yaya": mevcut yürüyüş modeli (graph.py).
* "karisik": araçla gidilebildiği yere kadar gidilir, sonra yürünür. Hangi noktada
  aracın bırakılacağını algoritma kendisi seçer (iki katmanlı graf, aşağıda).

Araç tipi (binek, 4x4, motosiklet) her yol türünde hızı ve izin verilen en dik eğimi
belirler. Asfalt yollarda eğim sınırı uygulanmaz (yol zaten araç için yapılmış ve 30 m
DEM yol eğimini olduğundan dik gösterebilir). Toprak yol (track), patika ve yol dışı
sürüşte ise eğim sınırı uygulanır: "araç buradan çıkabilir mi?" sorusunun cevabı budur.

Karışık mod, iki katmanlı tek bir graf ile çözülür:
    düğüm i       -> araçtayım, hücre i
    düğüm N + i   -> yayayım, hücre i
Araç katmanından yaya katmanına her sürülebilir hücrede park süresi kadar maliyetli bir
geçiş kenarı vardır; geri dönüş yoktur. Dijkstra en iyi park yerini kendisi bulur.

Hızlar ve eğim sınırları literatürdeki tipik değerlerden seçilmiş başlangıç değerleridir,
kalibre edilmemiştir. Bu yüzden VEHICLES sözlüğünde açıkça yazılıdır.
"""
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.sparse import bmat, csr_matrix, diags
from scipy.sparse.csgraph import dijkstra

from .graph import NEIGHBORS, CostGraph, _shift
from .region import Region

# Yol türü kodları (road raster). Büyük yol küçük yolun üstüne yazılır.
ROAD_TYPES = {
    0: "Yol yok",
    1: "Otoyol / devlet yolu",
    2: "Ana yol (il yolu)",
    3: "Tali yol / köy yolu",
    4: "Mahalle / servis yolu",
    5: "Toprak yol (track)",
    6: "Patika",
    7: "Yaya yolu / merdiven",
}
HIGHWAY_TO_ROAD = {
    "motorway": 1, "motorway_link": 1, "trunk": 1, "trunk_link": 1,
    "primary": 2, "primary_link": 2, "secondary": 2, "secondary_link": 2,
    "tertiary": 3, "tertiary_link": 3, "unclassified": 3, "road": 3,
    "residential": 4, "living_street": 4, "service": 4,
    "track": 5,
    "path": 6, "bridleway": 6, "cycleway": 6,
    "footway": 7, "pedestrian": 7, "steps": 7,
}
PAVED = (1, 2, 3, 4)


@dataclass(frozen=True)
class Vehicle:
    name: str
    speed_kmh: dict          # yol türü -> km/sa (yoksa geçemez)
    max_grade: dict          # yol türü -> en dik eğim (oran, 0.15 = %15); asfaltta sınır yok
    offroad_kmh: float = 0   # yol dışı sürüş hızı (0 = yol dışına çıkamaz)
    offroad_grade: float = 0


VEHICLES = {
    "binek": Vehicle(
        "Binek otomobil",
        speed_kmh={1: 90, 2: 60, 3: 45, 4: 25, 5: 12},
        max_grade={5: 0.15},
    ),
    "4x4": Vehicle(
        "Arazi aracı (4x4)",
        speed_kmh={1: 85, 2: 60, 3: 45, 4: 25, 5: 20, 6: 8},
        max_grade={5: 0.35, 6: 0.25},
        offroad_kmh=8, offroad_grade=0.20,
    ),
    "motosiklet": Vehicle(
        "Motosiklet",
        speed_kmh={1: 80, 2: 60, 3: 45, 4: 25, 5: 20, 6: 12, 7: 6},
        max_grade={5: 0.30, 6: 0.30, 7: 0.12},
        offroad_kmh=6, offroad_grade=0.15,
    ),
}
# Yol dışı sürüşte arazi örtüsüne göre hız çarpanı (orman, yapılaşmış alan, su geçilemez)
OFFROAD_LANDCOVER = {20: 0.5, 30: 1.0, 40: 0.7, 60: 0.9, 100: 0.8}

MODES = ("yaya", "arac", "karisik")
PARK_SECONDS = 120.0   # aracı bırakıp yürüyüşe geçme süresi


class VehicleError(ValueError):
    pass


def road_raster(region: Region) -> np.ndarray:
    """OSM yollarını yol türü koduyla rasterleştirir. GeoJSON yoksa paths.tif'ten türetir."""
    cached = getattr(region, "_roads", None)
    if cached is not None:
        return cached
    path = region.meta.get("_dir")
    roads = None
    if path:
        from pathlib import Path
        import json

        f = Path(path) / "osm_ways.geojson"
        if f.exists():
            from rasterio.features import rasterize

            data = json.loads(f.read_text(encoding="utf-8"))
            by_code: dict[int, list] = {}
            for feat in data["features"]:
                code = HIGHWAY_TO_ROAD.get(feat["properties"].get("highway"))
                if code:
                    by_code.setdefault(code, []).append(feat["geometry"])
            roads = np.zeros(region.shape, dtype="uint8")
            # Küçük koddan büyüğe değil, büyük koddan (önemsiz yol) küçüğe yaz: ana yol üstte kalsın
            for code in sorted(by_code, reverse=True):
                geoms = [_to_utm(region, g) for g in by_code[code]]
                rasterize(((g, code) for g in geoms), out=roads, transform=region.transform,
                          all_touched=True)
    if roads is None:
        roads = np.select([region.paths == 1, region.paths == 2, region.paths == 3], [3, 5, 6], 0).astype("uint8")
    object.__setattr__(region, "_roads", roads)
    return roads


# ------------------------------------------------------------------ deprem hasar verisi (varsa)
DAMAGE_ROAD_FACTOR = {1: 0.8, 2: 0.5, 3: 0.2}    # yakınındaki en ağır bina hasarına göre yol hız çarpanı
DAMAGE_WALK_FACTOR = {0: 0.8, 1: 0.7, 2: 0.5, 3: 0.3}   # yapılaşmış alanda yürüme çarpanı


def grade_code(text) -> int:
    t = str(text or "").lower()
    if "destroy" in t or "yıkıl" in t:
        return 3
    if "possib" in t:
        return 1
    if "damag" in t or "hasar" in t:
        return 2
    return 0


def damage_layers(region: Region):
    """data/<bölge>/damage_emsr648.geojson -> (bina hasar derecesi rasteri 0-3, kapalı yol maskesi, kapsama maskesi).

    Bina hasarı 30 m çevresine yayılır (enkaz yola taşar). Kapsama: herhangi bir hasar kaydına 300 m'den
    yakın hücreler; dışında veri yok sayılır ve genel enkaz katsayısı geçerli kalır. Dosya yoksa None.
    """
    if hasattr(region, "_damage"):
        return region._damage
    out = None
    d = region.meta.get("_dir")
    if d:
        import json
        from pathlib import Path

        f = Path(d) / "damage_emsr648.geojson"
        if f.exists():
            from rasterio.features import rasterize
            from scipy.ndimage import binary_dilation, grey_dilation

            feats = json.loads(f.read_text(encoding="utf-8"))["features"]
            grade = np.zeros(region.shape, np.uint8)
            road_grade = np.zeros(region.shape, np.uint8)
            road_geoms: dict[int, list] = {}
            for ft in feats:
                pr, g = ft.get("properties", {}), ft.get("geometry")
                if not g:
                    continue
                if pr.get("kind") == "road":
                    # Yıkılmış yol kesimi kapalı; hasarlı / olası hasarlı yavaş (bina hasarıyla aynı çarpanlar)
                    code = grade_code(pr.get("grade") or pr.get("damage_gra")) or 3
                    if g["type"] == "LineString":
                        road_geoms.setdefault(code, []).append(_to_utm(region, g))
                    elif g["type"] == "Point":
                        r, c = region.lonlat_to_rowcol(*g["coordinates"][:2])
                        if region.contains(r, c):
                            road_grade[r, c] = max(road_grade[r, c], code)
                    continue
                code = grade_code(pr.get("grade"))
                if not code:
                    continue
                pts = [g["coordinates"]] if g["type"] == "Point" else (
                    g["coordinates"][0] if g["type"] == "Polygon" else [])
                for lon, lat, *_ in pts[:1] if g["type"] == "Point" else pts:
                    r, c = region.lonlat_to_rowcol(lon, lat)
                    if region.contains(r, c):
                        grade[r, c] = max(grade[r, c], code)
            for code in sorted(road_geoms):
                # all_touched kapalı: kapanmayı yolun kendisiyle sınırla, kesişen yolları gereksiz kapatma
                rasterize(((g, code) for g in road_geoms[code]), out=road_grade,
                          transform=region.transform, all_touched=False)
            blocked = road_grade == 3
            any_rec = (grade > 0) | (road_grade > 0)
            grade = np.maximum(grade, np.where(road_grade < 3, road_grade, 0))
            covered = binary_dilation(any_rec, iterations=max(1, int(300 / region.cell_size)))
            grade = grey_dilation(grade, size=(3, 3))
            out = (grade, blocked, covered)
    object.__setattr__(region, "_damage", out)
    return out


def _to_utm(region: Region, geom: dict) -> dict:
    xs, ys = zip(*geom["coordinates"])
    ux, uy = region._to_utm.transform(np.array(xs), np.array(ys))
    return {"type": "LineString", "coordinates": list(zip(ux.tolist(), uy.tolist()))}


def _smooth_dem(region: Region) -> np.ndarray:
    cached = getattr(region, "_smooth", None)
    if cached is None:
        cached = gaussian_filter(region.elevation, 1.0)
        object.__setattr__(region, "_smooth", cached)
    return cached


def cell_speed(region: Region, vehicle: Vehicle, offroad: bool, rubble: float, use_damage: bool = False):
    """Her hücre için araç hızı (m/s, 0 = geçilemez) ve izin verilen en dik eğim."""
    roads = road_raster(region)
    speed = np.zeros(region.shape)
    grade = np.full(region.shape, np.inf)
    for code, kmh in vehicle.speed_kmh.items():
        m = roads == code
        speed[m] = kmh / 3.6
        if code in vehicle.max_grade:
            grade[m] = vehicle.max_grade[code]
    if offroad and vehicle.offroad_kmh:
        lut = np.zeros(256)
        for code, f in OFFROAD_LANDCOVER.items():
            lut[code] = f
        off = (speed == 0) & (lut[region.landcover] > 0)
        speed[off] = vehicle.offroad_kmh / 3.6 * lut[region.landcover][off]
        grade[off] = vehicle.offroad_grade
    # Deprem sonrası: yapılaşmış alandaki yollar enkazla kısmen kapalı
    built = region.landcover == 50
    dmg = damage_layers(region) if use_damage else None
    if dmg is None:
        speed[built] *= rubble
    else:
        dgrade, blocked, covered = dmg
        # Hasar verisinin kapsadığı yerde gerçek hasar, dışında genel enkaz katsayısı
        speed[built & ~covered] *= rubble
        for code, f in DAMAGE_ROAD_FACTOR.items():
            speed[covered & (dgrade == code)] *= f
        speed[blocked] = 0
    speed[~np.isfinite(region.elevation)] = 0
    return speed, grade


def build_vehicle_graph(region: Region, vehicle: Vehicle, offroad: bool = False,
                        rubble: float = 1.0, use_damage: bool = False) -> CostGraph:
    speed, grade_lim = cell_speed(region, vehicle, offroad, rubble, use_damage)
    elev = _smooth_dem(region)
    h, w = elev.shape
    res = region.cell_size
    ok_cell = speed > 0
    ids = np.arange(h * w, dtype=np.int32).reshape(h, w)
    src_all, dst_all, cost_all = [], [], []
    for dr, dc in NEIGHBORS:
        rs = slice(max(0, -dr), h - max(0, dr))
        cs = slice(max(0, -dc), w - max(0, dc))
        rt = slice(max(0, dr), h - max(0, -dr))
        ct = slice(max(0, dc), w - max(0, -dc))
        dist = res * np.hypot(dr, dc)
        grad = np.abs(elev[rt, ct] - elev[rs, cs]) / dist
        ok = ok_cell[rs, cs] & ok_cell[rt, ct]
        ok &= grad <= np.minimum(grade_lim[rs, cs], grade_lim[rt, ct])
        # Hücreler arası hız: iki hücrenin yavaş olanı (toprak yoldan asfalta geçiş gibi)
        v = np.minimum(speed[rs, cs], speed[rt, ct])
        if abs(dr) + abs(dc) == 3:
            sr, sc = int(np.sign(dr)), int(np.sign(dc))
            m1, m2 = ((sr, 0), (sr, dc)) if abs(dr) == 2 else ((0, sc), (dr, sc))
            for mr, mc in (m1, m2):
                ok &= _shift(ok_cell, mr, mc)[rs, cs]
                v = np.minimum(v, _shift(speed, mr, mc)[rs, cs])
        with np.errstate(divide="ignore"):
            cost = dist / v
        src_all.append(ids[rs, cs][ok])
        dst_all.append(ids[rt, ct][ok])
        cost_all.append(cost[ok])
    g = csr_matrix((np.concatenate(cost_all), (np.concatenate(src_all), np.concatenate(dst_all))),
                   shape=(h * w, h * w))
    return CostGraph(g, None, (h, w))


class VehicleGraphCache:
    def __init__(self, region: Region, size: int = 4):
        self.region, self.size = region, size
        self._items: OrderedDict = OrderedDict()
        self._lock = Lock()

    def get(self, vehicle: str, offroad: bool, rubble: float, use_damage: bool = False) -> CostGraph:
        if vehicle not in VEHICLES:
            raise VehicleError(f"araç tipi şunlardan biri olmalı: {', '.join(VEHICLES)}")
        use_damage = bool(use_damage and damage_layers(self.region) is not None)
        key = (vehicle, bool(offroad and VEHICLES[vehicle].offroad_kmh), round(rubble, 2), use_damage)
        with self._lock:
            if key in self._items:
                self._items.move_to_end(key)
                return self._items[key]
        g = build_vehicle_graph(self.region, VEHICLES[vehicle], key[1], key[2], key[3])
        with self._lock:
            self._items[key] = g
            while len(self._items) > self.size:
                self._items.popitem(last=False)
        return g


# ------------------------------------------------------------------ yardımcılar
def drivable_mask(graph: CostGraph) -> np.ndarray:
    deg = np.diff(graph.forward.indptr)
    return (deg > 0).reshape(graph.shape)


def snap(region: Region, mask: np.ndarray, lonlat, max_m: float = 1500.0) -> tuple[int, float]:
    """Noktayı maske içindeki en yakın hücreye taşır. (düğüm, taşınan mesafe m)"""
    r, c = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(r, c):
        raise VehicleError("nokta pilot bölgenin dışında")
    if mask[r, c]:
        return r * mask.shape[1] + c, 0.0
    win = int(max_m / region.cell_size) + 1
    r0, r1 = max(0, r - win), min(mask.shape[0], r + win + 1)
    c0, c1 = max(0, c - win), min(mask.shape[1], c + win + 1)
    sub = mask[r0:r1, c0:c1]
    if not sub.any():
        raise VehicleError(f"noktanın {max_m / 1000:.1f} km yakınında bu araçla gidilebilen yol yok")
    rr, cc = np.nonzero(sub)
    d = np.hypot(rr + r0 - r, cc + c0 - c)
    i = int(np.argmin(d))
    dist = float(d[i]) * region.cell_size
    if dist > max_m:
        raise VehicleError(f"noktanın {max_m / 1000:.1f} km yakınında bu araçla gidilebilen yol yok")
    return int(rr[i] + r0) * mask.shape[1] + int(cc[i] + c0), dist


def mixed_graph(car: CostGraph, walk: CostGraph, park_s: float = PARK_SECONDS) -> csr_matrix:
    n = car.shape[0] * car.shape[1]
    drivable = drivable_mask(car).ravel().astype(float)
    # Seyrek matriste 0 "kenar yok" demektir: park süresi 0 ise geçiş kenarları silinmesin
    transfer = diags(np.where(drivable > 0, max(park_s, 1e-3), 0.0), format="csr")
    transfer.eliminate_zeros()
    return bmat([[car.forward, transfer], [None, walk.forward]], format="csr")


def _path(pred: np.ndarray, src: int, dst: int) -> list[int]:
    path = [dst]
    while path[-1] != src:
        p = int(pred[path[-1]])
        if p < 0:
            raise VehicleError("iki nokta arasında bu modla geçilebilir bir rota yok")
        path.append(p)
    path.reverse()
    return path


def _segment(region: Region, nodes: list[int], times: list[float], kind: str) -> dict:
    h, w = region.shape
    nodes = np.asarray(nodes)
    rows, cols = np.divmod(nodes, w)
    lons, lats = region.rowcol_to_lonlat(rows, cols)
    step = np.hypot(np.diff(rows), np.diff(cols)) * region.cell_size
    elev = region.elevation[rows, cols]
    dist = float(np.hypot(step, np.diff(elev)).sum()) if len(nodes) > 1 else 0.0
    roads = road_raster(region)[rows, cols]
    by_type: dict[str, float] = {}
    for code, d in zip(roads[1:].tolist(), step.tolist()):
        name = ROAD_TYPES.get(code, "?") if kind == "arac" else ("Yol/patika" if code else "Arazi")
        by_type[name] = by_type.get(name, 0.0) + d
    return {
        "type": "Feature",
        "geometry": {"type": "LineString",
                     "coordinates": [[round(float(x), 6), round(float(y), 6)] for x, y in zip(lons, lats)]},
        "properties": {
            "kind": kind,
            "distance_m": round(dist, 1),
            "duration_s": round(float(times[-1] - times[0]), 1) if len(times) else 0.0,
            "by_type": [{"name": k, "distance_m": round(v, 1)} for k, v in
                        sorted(by_type.items(), key=lambda kv: -kv[1])],
        },
    }


def _locate_walk(region: Region, walk: CostGraph, lonlat, name: str) -> int:
    r, c = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(r, c):
        raise VehicleError(f"{name} pilot bölgenin dışında")
    node = walk.node(r, c)
    if walk.forward.indptr[node] == walk.forward.indptr[node + 1]:
        raise VehicleError(f"{name} yürünemez arazide (su, çok dik yamaç ya da veri yok)")
    return node


# ------------------------------------------------------------------ rota
def plan(region: Region, mode: str, points: list, car: CostGraph | None, walk: CostGraph | None,
         park_point=None, park_s: float = PARK_SECONDS) -> dict:
    """Araç / karışık rota. Dönen: {"segments": [Feature...], "summary": {...}, "snaps": [...]}"""
    if mode not in ("arac", "karisik"):
        raise VehicleError("mode 'arac' ya da 'karisik' olmalı")
    if len(points) < 2:
        raise VehicleError("en az iki nokta gerekli")
    n = region.shape[0] * region.shape[1]
    mask = drivable_mask(car)
    segments, snaps = [], []

    def car_legs(pts) -> tuple[list[int], list[float]]:
        nodes_all, times_all = [], []
        snapped = []
        for i, p in enumerate(pts):
            node, d = snap(region, mask, p)
            snapped.append(node)
            snaps.append({"index": i, "moved_m": round(d, 1)})
        t0 = 0.0
        for a, b in zip(snapped, snapped[1:]):
            times, pred = dijkstra(car.forward, indices=a, return_predecessors=True)
            if not np.isfinite(times[b]):
                raise VehicleError("bu araçla iki nokta arasında yol bağlantısı yok "
                                   "(yol ağı kopuk ya da eğim sınırı aşılıyor)")
            path = _path(pred, a, b)
            seg_nodes = path if not nodes_all else path[1:]
            nodes_all.extend(seg_nodes)
            times_all.extend((t0 + times[seg_nodes]).tolist())
            t0 = times_all[-1]
        return nodes_all, times_all

    if mode == "arac":
        nodes, times = car_legs(points)
        segments.append(_segment(region, nodes, times, "arac"))
    elif park_point is not None:
        # Aracın bırakıldığı yer biliniyor: başlangıç -> park (araç), park -> bitiş (yaya)
        nodes, times = car_legs([points[0], park_point])
        segments.append(_segment(region, nodes, times, "arac"))
        src = _locate_walk(region, walk, region.rowcol_to_lonlat(*divmod(nodes[-1], region.shape[1])), "park yeri")
        dst = _locate_walk(region, walk, points[-1], "bitiş")
        wt, pred = dijkstra(walk.forward, indices=src, return_predecessors=True)
        if not np.isfinite(wt[dst]):
            raise VehicleError("park yerinden bitişe yürünebilir bir rota yok")
        wpath = _path(pred, src, dst)
        t0 = times[-1] + park_s
        segments.append(_segment(region, wpath, (t0 + wt[wpath]).tolist(), "yaya"))
    else:
        g = mixed_graph(car, walk, park_s)
        src, d = snap(region, mask, points[0])
        snaps.append({"index": 0, "moved_m": round(d, 1)})
        dst = n + _locate_walk(region, walk, points[-1], "bitiş")
        times, pred = dijkstra(g, indices=src, return_predecessors=True)
        if not np.isfinite(times[dst]):
            raise VehicleError("başlangıçtan bitişe araç + yürüyüşle ulaşılamıyor")
        path = _path(pred, src, dst)
        car_nodes = [p for p in path if p < n]
        walk_nodes = [p - n for p in path if p >= n]
        car_times = times[[p for p in path if p < n]].tolist()
        walk_times = times[[p for p in path if p >= n]].tolist()
        if len(car_nodes) > 1:
            segments.append(_segment(region, car_nodes, car_times, "arac"))
        segments.append(_segment(region, walk_nodes, walk_times, "yaya"))

    car_seg = [s for s in segments if s["properties"]["kind"] == "arac"]
    walk_seg = [s for s in segments if s["properties"]["kind"] == "yaya"]
    total = sum(s["properties"]["duration_s"] for s in segments)
    if walk_seg and car_seg:
        total += park_s
    summary = {
        "car_m": round(sum(s["properties"]["distance_m"] for s in car_seg), 1),
        "car_s": round(sum(s["properties"]["duration_s"] for s in car_seg), 1),
        "walk_m": round(sum(s["properties"]["distance_m"] for s in walk_seg), 1),
        "walk_s": round(sum(s["properties"]["duration_s"] for s in walk_seg), 1),
        "total_s": round(total, 1),
        "park": walk_seg[0]["geometry"]["coordinates"][0] if (walk_seg and car_seg) else None,
    }
    return {"segments": segments, "summary": summary, "snaps": snaps}


def reach_times(region: Region, mode: str, point, minutes: float, car: CostGraph,
                walk: CostGraph | None, park_s: float = PARK_SECONDS) -> np.ndarray:
    """Araçla ya da araç + yürüyüşle her hücreye en kısa süre (dakika, ulaşılamayan NaN)."""
    n = region.shape[0] * region.shape[1]
    src, _ = snap(region, drivable_mask(car), point)
    limit = minutes * 60
    if mode == "arac":
        t = dijkstra(car.forward, indices=src, limit=limit)
    else:
        tt = dijkstra(mixed_graph(car, walk, park_s), indices=src, limit=limit)
        t = np.minimum(tt[:n], tt[n:])
    t = t.reshape(region.shape) / 60.0
    t[~np.isfinite(t)] = np.nan
    return t
