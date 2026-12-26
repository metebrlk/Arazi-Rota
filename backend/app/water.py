"""Suda kaybolan kişi için akıntıyla sürüklenme tahmini (nehir / dere).

Amaç: "Kişi X noktasında suya düştü. 1 saat, 6 saat, 1 gün, 3 gün sonra nerede olabilir,
nerelerde takılmış olabilir?" sorusuna öncelikli arama koridoru üretmek.

Adımlar:
1. Akış ağı: DEM'den akış yönü ve birikim (priority-flood + D8). WorldCover su hücreleri
   DEM'e "yakılır" (10 m alçaltılır) ki akış nehir yatağını izlesin.
2. Düşme noktası en yakın akarsu hücresine taşınır, oradan bölge sınırına kadar akış
   yolu çıkarılır (1 boyutlu nehir ekseni).
3. Hız: Manning denklemi + hidrolik geometri (genişlik W = a·Q^0.5). Geniş kanal için
   kapalı form: v = a^-0.4 · Q^0.2 · S^0.3 · n^-0.6. Pürüzlülük n ve genişlik katsayısı a
   bilinmediği için her parçacıkta rastgele seçilir (belirsizlik bu yolla taşınır).
4. Monte Carlo: 2000 parçacık. Her biri yüzeyde ya da dipte ilerler, takılma noktalarında
   (köprü ayağı, keskin kıvrım, yavaş akan kesim) belli bir olasılıkla takılır.
5. Ceset davranışı (kişi yüzmüyorsa): genelde kısa sürede batar, dipte akıntıdan çok daha
   yavaş ilerler. Çürüme gazlarıyla yüzeye çıkma süresi su sıcaklığına bağlıdır; burada
   birikmiş derece-gün (ADD) kuralıyla kaba olarak tahmin edilir. Çok soğuk suda (<4 °C)
   yüzeye çıkış haftalar sürebilir, 3 günlük ufukta çıkmaz kabul edilir.

Önemli sınırlar (raporda açıkça yazılmalı):
- Batimetri (derinlik), dip malzemesi ve gerçek kesit verisi yok. Hız tahmini mertebe düzeyindedir.
- Baraj, regülatör ve savak yalnız OSM'de kayıtlıysa bilinir (osm_water.geojson).
- Kollardan gelen ek debi ihmal edilir (debi düşme noktasındaki değerdir).
- Katsayılar (takılma olasılıkları, dip hızı oranı, ADD) literatürden esinlenen kaba
  değerlerdir ve kalibre edilmemiştir. Sonuç "kesin konum" değil "arama önceliği"dir.
"""
import heapq
from dataclasses import dataclass, field

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .region import Region

CHANNEL_KM2 = 1.0          # bu alandan fazla su toplayan hücre akarsu sayılır
D8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


class WaterError(ValueError):
    pass


# ------------------------------------------------------------------ OSM su yapıları (varsa)
def osm_water(region: Region) -> dict | None:
    """data/<bölge>/osm_water.geojson: akarsu eksenleri, baraj, savak, köprü (fetch_water_features.py)."""
    if hasattr(region, "_osm_water"):
        return region._osm_water
    out = None
    d = region.meta.get("_dir")
    if d:
        import json
        from pathlib import Path

        f = Path(d) / "osm_water.geojson"
        if f.exists():
            from rasterio.features import rasterize

            from .vehicle import _to_utm

            feats = json.loads(f.read_text(encoding="utf-8"))["features"]
            rivers = np.zeros(region.shape, np.uint8)     # 2 = nehir/kanal, 1 = dere
            bridges = np.zeros(region.shape, bool)
            barriers = []                                  # (satır, sütun, tür, ad)
            lines = {"river": [], "stream": [], "bridge": []}
            for ft in feats:
                k, g = ft["properties"]["kind"], ft["geometry"]
                if g["type"] == "LineString" and len(g["coordinates"]) >= 2 and k in lines:
                    lines[k].append(_to_utm(region, g))
                elif k in ("dam", "weir", "waterfall", "lock_gate"):
                    coords = g["coordinates"] if g["type"] == "LineString" else [g["coordinates"]]
                    lon = float(np.mean([c[0] for c in coords]))
                    lat = float(np.mean([c[1] for c in coords]))
                    r, c = region.lonlat_to_rowcol(lon, lat)
                    if region.contains(r, c):
                        barriers.append((r, c, k, ft["properties"].get("name")))
            for k, val in (("stream", 1), ("river", 2)):
                if lines[k]:
                    rasterize(((g, val) for g in lines[k]), out=rivers, transform=region.transform, all_touched=True)
            if lines["bridge"]:
                bridges = rasterize(((g, 1) for g in lines["bridge"]), out_shape=region.shape,
                                    transform=region.transform, all_touched=True).astype(bool)
            # Akış yönünde (OSM çizgileri akış yönünde çizilir) tekdüze azalan oyma profili
            carve = []
            for k, depth in (("stream", 5.0), ("river", 15.0)):
                for g in lines[k]:
                    carve.append((_densify(region, g["coordinates"]), depth))
            out = {"rivers": rivers, "bridges": bridges, "barriers": barriers, "carve": carve}
    object.__setattr__(region, "_osm_water", out)
    return out


def _densify(region: Region, coords) -> np.ndarray:
    """UTM çizgisini yarım hücre aralıkla örnekleyip (satır, sütun) dizisine çevirir."""
    pts = []
    step = region.cell_size / 2
    for (x0, y0), (x1, y1) in zip(coords, coords[1:]):
        n = max(1, int(np.hypot(x1 - x0, y1 - y0) / step))
        t = np.arange(n) / n
        pts.append(np.column_stack([x0 + (x1 - x0) * t, y0 + (y1 - y0) * t]))
    pts.append(np.array([coords[-1]]))
    xy = np.vstack(pts)
    inv = ~region.transform
    cols, rows = inv * (xy[:, 0], xy[:, 1])
    rc = np.column_stack([np.floor(rows), np.floor(cols)]).astype(int)
    keep = np.r_[True, np.any(np.diff(rc, axis=0) != 0, axis=1)]
    return rc[keep]


def _carve(elev: np.ndarray, carve: list) -> None:
    """OSM akarsu eksenini, akış yönünde hiç yükselmeyecek şekilde DEM'e oyar."""
    h, w = elev.shape
    for rc, depth in carve:
        ok = (rc[:, 0] >= 0) & (rc[:, 0] < h) & (rc[:, 1] >= 0) & (rc[:, 1] < w)
        rc = rc[ok]
        if len(rc) < 2:
            continue
        z = elev[rc[:, 0], rc[:, 1]] - depth
        z = np.minimum.accumulate(z - np.arange(len(z)) * 1e-3)
        elev[rc[:, 0], rc[:, 1]] = np.minimum(elev[rc[:, 0], rc[:, 1]], z)


# ------------------------------------------------------------------ akış ağı
@dataclass
class Hydro:
    receiver: np.ndarray     # her hücrenin suyunu verdiği hücre (düz indeks), -1 = bölge dışı
    area_km2: np.ndarray     # yukarı havza alanı (bölge içindeki kısmı)
    channel: np.ndarray      # bool: akarsu hücresi


def hydrology(region: Region) -> Hydro:
    cached = getattr(region, "_hydro", None)
    if cached is not None:
        return cached
    elev = region.elevation.copy()
    elev[~np.isfinite(elev)] = -1e6           # veri yok = dışarı akış
    elev[region.landcover == 80] -= 10.0      # su hücrelerini yatağa yak
    osm = osm_water(region)
    if osm is not None:                       # OSM akarsu eksenleri varsa akış yönünde oy
        _carve(elev, osm["carve"])
    h, w = elev.shape
    n = h * w
    z = elev.ravel().tolist()
    visited = bytearray(n)
    recv = [-1] * n
    order = []
    heap = []
    # Akarsunun bölgeye GİRDİĞİ kenar hücreleri çıkış sayılmaz (yoksa kolun suyu geri "çıkar")
    inflow = set()
    if osm is not None:
        for rc, _ in osm["carve"]:
            for r, c in rc[:4]:
                if 0 <= r < h and 0 <= c < w:
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            inflow.add((r + dr) * w + (c + dc))
    for i in range(n):
        r, c = divmod(i, w)
        if (r == 0 or c == 0 or r == h - 1 or c == w - 1) and i not in inflow:
            heap.append((z[i], i))
            visited[i] = 1
    heapq.heapify(heap)
    pop, push = heapq.heappop, heapq.heappush
    # Priority-flood (Barnes vd. 2014): en alçaktan başlayıp yukarı doğru yayılır. Her hücre
    # ilk kez kimden "keşfedildiyse" suyunu ona verir. Çukurlar ve düzlükler kendiliğinden çözülür.
    while heap:
        zi, i = pop(heap)
        order.append(i)
        r, c = divmod(i, w)
        for dr, dc in D8:
            r2, c2 = r + dr, c + dc
            if 0 <= r2 < h and 0 <= c2 < w:
                j = r2 * w + c2
                if not visited[j]:
                    visited[j] = 1
                    recv[j] = i
                    zj = z[j]
                    if zj <= zi:
                        zj = zi + 1e-4
                    z[j] = zj
                    push(heap, (zj, j))
    acc = [1] * n
    for i in reversed(order):
        j = recv[i]
        if j >= 0:
            acc[j] += acc[i]
    area = np.array(acc, dtype=float).reshape(h, w) * region.cell_size ** 2 / 1e6
    channel = (area >= CHANNEL_KM2) | (region.landcover == 80)
    if osm is not None:
        channel |= osm["rivers"] > 0
    from .coast import sea_mask

    channel &= ~sea_mask(region)              # deniz akarsu değildir
    hydro = Hydro(np.array(recv, dtype=np.int64), area, channel)
    object.__setattr__(region, "_hydro", hydro)
    return hydro


def snap_to_channel(region: Region, hydro: Hydro, lonlat, max_m: float = 400.0) -> tuple[int, float]:
    r, c = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(r, c):
        raise WaterError("nokta pilot bölgenin dışında")
    win = int(max_m / region.cell_size) + 1
    r0, r1 = max(0, r - win), min(region.shape[0], r + win + 1)
    c0, c1 = max(0, c - win), min(region.shape[1], c + win + 1)
    sub = hydro.channel[r0:r1, c0:c1]
    if not sub.any():
        raise WaterError(f"noktanın {max_m:.0f} m yakınında akarsu bulunamadı")
    rr, cc = np.nonzero(sub)
    # Aynı mesafedeyse büyük akarsu tercih edilir
    d = np.hypot(rr + r0 - r, cc + c0 - c) * region.cell_size
    score = d - 30 * np.log10(hydro.area_km2[rr + r0, cc + c0])
    i = int(np.argmin(score))
    if d[i] > max_m:
        raise WaterError(f"noktanın {max_m:.0f} m yakınında akarsu bulunamadı")
    return int(rr[i] + r0) * region.shape[1] + int(cc[i] + c0), float(d[i])


# ------------------------------------------------------------------ akış yolu
@dataclass
class RiverPath:
    """Akış ekseni. ends_at_sea: yol denizde mi bitiyor (yoksa bölge sınırında)."""
    nodes: np.ndarray        # düz indeksler, düşme noktasından aşağı
    s: np.ndarray            # kümülatif mesafe (m), hücre merkezleri
    slope: np.ndarray        # yerel eğim (oran)
    area_km2: np.ndarray
    lonlat: np.ndarray       # (k, 2)
    snags: list = field(default_factory=list)   # {"i", "type", "p_surface", "p_bottom"}


def downstream_path(region: Region, hydro: Hydro, start: int, max_cells: int = 20000) -> RiverPath:
    from .coast import sea_mask

    sea = sea_mask(region).ravel()
    nodes = [start]
    while len(nodes) < max_cells:
        nxt = int(hydro.receiver[nodes[-1]])
        if nxt < 0:
            break
        nodes.append(nxt)
        if sea[nxt]:          # denize ulaştı: akarsu yolu biter (sonrası kıyı modülünün işi)
            break
    nodes = np.array(nodes)
    h, w = region.shape
    rows, cols = np.divmod(nodes, w)
    step = np.hypot(np.diff(rows), np.diff(cols)) * region.cell_size
    s = np.concatenate([[0.0], np.cumsum(step)])
    elev = gaussian_filter1d(region.elevation[rows, cols].astype(float), 8, mode="nearest")
    # Yerel eğim: ±500 m penceredeki yükseklik farkı / mesafe (DEM gürültüsünü azaltır)
    slope = np.empty(len(nodes))
    for k in range(len(nodes)):
        a = np.searchsorted(s, s[k] - 500)
        b = min(len(s) - 1, np.searchsorted(s, s[k] + 500))
        ds = s[b] - s[a]
        slope[k] = (elev[a] - elev[b]) / ds if ds > 0 else 0.0
    slope = np.clip(slope, 3e-4, 0.08)
    lons, lats = region.rowcol_to_lonlat(rows, cols)
    path = RiverPath(nodes, s, slope, hydro.area_km2[rows, cols], np.column_stack([lons, lats]))
    path.snags = find_snags(region, path, rows, cols)
    return path


def find_snags(region: Region, path: RiverPath, rows, cols) -> list[dict]:
    """Takılma noktaları: köprü (yol nehri kesiyor), keskin kıvrım, yavaş kesim."""
    from .vehicle import road_raster

    roads = road_raster(region)
    h, w = region.shape
    snags = []
    k = len(rows)
    # Akış yönü: D8 zikzakını gidermek için yumuşatılmış eksen üzerinden
    idx = np.arange(k)
    sr = gaussian_filter1d(rows.astype(float), 4, mode="nearest")
    sc = gaussian_filter1d(cols.astype(float), 4, mode="nearest")
    a, b = np.clip(idx - 3, 0, k - 1), np.clip(idx + 3, 0, k - 1)
    heading = np.arctan2(sr[b] - sr[a], sc[b] - sc[a])
    osm = osm_water(region)
    last_bridge = -99
    if osm is not None and osm["bridges"].any():
        # OSM'deki köprü çizgileri akış yolunu kesiyorsa köprü (sezgiden daha güvenilir)
        for i in range(1, k - 1):
            if osm["bridges"][rows[i], cols[i]] and i - last_bridge > 5:
                snags.append({"i": i, "type": "köprü (OSM)", "p_surface": 0.04, "p_bottom": 0.15})
                last_bridge = i
    else:
        for i in range(1, k - 1):
            r, c = rows[i], cols[i]
            # Köprü: yol hücresi ve akışa dik iki yanda da yol var (nehre paralel yolu elemek için)
            if 0 < roads[r, c] <= 6 and i - last_bridge > 5:
                pr, pc = -np.sin(heading[i]), np.cos(heading[i])   # akışa dik birim vektör
                side = []
                for sgn in (1, -1):
                    rr, cc = int(round(r + sgn * 2 * pr)), int(round(c + sgn * 2 * pc))
                    side.append(0 <= rr < h and 0 <= cc < w and roads[rr, cc] > 0)
                if all(side):
                    snags.append({"i": i, "type": "köprü", "p_surface": 0.04, "p_bottom": 0.15})
                    last_bridge = i
    if osm is not None and osm["barriers"]:
        # Baraj ve savak: akış yoluna 90 m'den yakınsa. Baraj gölü cesedi büyük olasılıkla tutar;
        # savak altındaki geri dönen akıntı (hidrolik sıçrama) da bilinen bir takılma yeridir.
        P = {"dam": (0.9, 0.95, "baraj"), "weir": (0.4, 0.6, "savak / regülatör"),
             "lock_gate": (0.5, 0.7, "kapak"), "waterfall": (0.2, 0.4, "çağlayan")}
        for (br, bc, kind, name) in osm["barriers"]:
            d = np.hypot(rows - br, cols - bc)
            i = int(np.argmin(d))
            if d[i] * region.cell_size <= 90 and 0 < i < k - 1:
                ps, pb, label = P[kind]
                snags.append({"i": i, "type": label + (f" ({name})" if name else ""), "p_surface": ps, "p_bottom": pb})
    # Keskin kıvrım: ~500 m içinde yön değişimi > 75°
    turn = np.abs(np.angle(np.exp(1j * (heading[np.clip(idx + 8, 0, k - 1)] - heading[np.clip(idx - 8, 0, k - 1)]))))
    last = -99
    for i in np.nonzero(turn > np.radians(75))[0]:
        if i - last > 15 and 0 < i < k - 1:
            snags.append({"i": int(i), "type": "keskin kıvrım (iç kıyı)", "p_surface": 0.02, "p_bottom": 0.08})
            last = i
    snags.sort(key=lambda x: x["i"])
    return snags


# ------------------------------------------------------------------ simülasyon
@dataclass
class DriftParams:
    discharge: list[float]            # m³/s, günlük seri (ilk değer düşme günü); tek değer de olur
    floating: bool = False            # True: canlı / can yelekli (yüzeyde kalır)
    water_temp_c: float = 12.0
    hours: tuple = (1, 6, 24, 72)
    particles: int = 2000
    seed: int = 7


def flood_scale(q: float) -> float:
    """Debi arttıkça takılma azalır (engeller su altında kalır, akış güçlenir). Kaba kural:
    10 m³/s'de 1, 150 m³/s'de ~0.26, çok düşük debide en fazla 1.3. (İlk sürümde üs 0.25 idi;
    Turunçlu vakasında taşkında cesedin denize ulaşmasını açıklayamadığı için güçlendirildi.)"""
    return float(np.clip((10.0 / max(q, 0.05)) ** 0.5, 0.15, 1.3))


def _hazard_cum(path: RiverPath, base_per_km: float, key: str, slow: np.ndarray, scale: float) -> np.ndarray:
    """Akış yolu boyunca kümülatif takılma tehlikesi H(s). P(s0->s1 arasında takılma) = 1-e^-(H1-H0)."""
    ds = np.diff(path.s, prepend=0.0)
    lam = base_per_km / 1000.0 * ds * np.where(slow, 3.0, 1.0)
    point = np.zeros(len(path.s))
    for sn in path.snags:
        point[sn["i"]] += -np.log(1 - sn[key])
    return np.cumsum((lam + point) * scale)


def simulate(path: RiverPath, p: DriftParams) -> dict:
    rng = np.random.default_rng(p.seed)
    N = p.particles
    q = np.maximum(np.asarray(p.discharge, dtype=float), 0.05)
    # Parçacık başına belirsiz hidrolik katsayılar
    n_man = rng.uniform(0.03, 0.07, N)
    a_w = rng.uniform(2.5, 6.0, N)
    mult = a_w ** -0.4 * n_man ** -0.6
    base_s = path.slope ** 0.3                        # yol boyunca
    v_ref = base_s * np.median(mult)                  # yavaş kesim tespiti için (Q=1'e göre)
    slow = (v_ref * q[0] ** 0.2) < 0.3
    scale = flood_scale(float(np.max(q)))
    H = {"p_surface": _hazard_cum(path, 0.02, "p_surface", slow, scale),
         "p_bottom": _hazard_cum(path, 0.25, "p_bottom", slow, scale)}

    surface_frac = rng.uniform(0.8, 1.05, N)
    bottom_frac = rng.uniform(0.05, 0.3, N)
    # Dipteki ceset, akıntı bir eşik hızı aşmadıkça yerinden oynamaz (sediment taşınımındaki
    # "harekete geçme eşiği" fikri). Eşik kaba aralık: 0.4-0.9 m/s.
    v_crit = rng.uniform(0.4, 0.9, N)
    if p.floating:
        resurface_h = np.full(N, np.inf)
        sink_h = np.full(N, np.inf)
    else:
        sink_h = rng.uniform(0.0, 0.05, N)            # boğulmada beden genelde ilk birkaç dakikada batar
        add = rng.uniform(60, 150, N)                 # yüzeye çıkış için derece-gün (kaba)
        resurface_h = np.where(p.water_temp_c >= 4, add / max(p.water_temp_c, 0.1) * 24, np.inf)

    pos = np.zeros(N)
    stuck = np.zeros(N, bool)
    budget = rng.exponential(1.0, N)
    used = np.zeros(N)
    L = path.s[-1]
    dt = 60.0
    horizon = max(p.hours)
    snaps = {}
    t = 0.0
    hours_sorted = sorted(p.hours)
    hi = 0
    while hi < len(hours_sorted):
        t += dt
        th = t / 3600
        day = min(int(th // 24), len(q) - 1)
        submerged = (th >= sink_h) & (th < resurface_h)
        # Yüzeye çıkan ceset dipte takılıysa gazla kurtulabilir
        just_up = (th >= resurface_h) & (th - dt / 3600 < resurface_h)
        free = just_up & stuck & (rng.random(N) < 0.5)
        stuck[free] = False
        budget[free] = used[free] + rng.exponential(1.0, free.sum())
        moving = ~stuck & (pos < L)
        idx = np.minimum(np.searchsorted(path.s, pos), len(path.s) - 1)
        v = q[day] ** 0.2 * base_s[idx] * mult
        v = np.clip(v, 0.05, 4.0)
        v = np.where(submerged, bottom_frac * np.maximum(v - v_crit, 0.0), surface_frac * v)
        v *= rng.lognormal(0, 0.2, N)
        new = np.where(moving, pos + v * dt, pos)
        new = np.minimum(new, L)
        for key, mask in (("p_bottom", submerged), ("p_surface", ~submerged)):
            m = moving & mask
            if not m.any():
                continue
            h0 = np.interp(pos[m], path.s, H[key])
            h1 = np.interp(new[m], path.s, H[key])
            u = used[m] + (h1 - h0)
            caught = u >= budget[m]
            # Takıldığı yer: tehlikenin bütçeyi doldurduğu nokta
            if caught.any():
                hz = h0[caught] + (budget[m][caught] - used[m][caught])
                cpos = np.interp(hz, H[key], path.s)
                sel = np.nonzero(m)[0][caught]
                new[sel] = np.maximum(pos[sel], cpos)
                stuck[sel] = True
            used[m] = np.minimum(u, budget[m])
        pos = new
        while hi < len(hours_sorted) and th >= hours_sorted[hi] - 1e-9:
            snaps[hours_sorted[hi]] = (pos.copy(), stuck.copy(), submerged.copy())
            hi += 1
        if th > horizon + 1:
            break
    return {"snapshots": snaps, "length_m": float(L), "slow": slow, "N": N, "snag_scale": scale}


# ------------------------------------------------------------------ özet
def summarize(path: RiverPath, sim: dict, top: int = 5) -> list[dict]:
    out = []
    L = sim["length_m"]
    N = sim["N"]
    k = len(path.s)
    for hours, (pos, stuck, sub) in sorted(sim["snapshots"].items()):
        exited = pos >= L - 1
        inside = ~exited
        idx = np.minimum(np.searchsorted(path.s, pos[inside]), k - 1)
        hist = np.bincount(idx, minlength=k) / N
        dens = gaussian_filter1d(hist, 3)
        cells = [[round(float(path.lonlat[i, 0]), 6), round(float(path.lonlat[i, 1]), 6), round(float(hist[i]), 4)]
                 for i in np.nonzero(hist > 0)[0]]
        # En olası arama noktaları: yoğunluk tepeleri, birbirinden en az 500 m uzak
        points = []
        d = dens.copy()
        for _ in range(top):
            i = int(np.argmax(d))
            if d[i] <= 0:
                break
            a, b = np.searchsorted(path.s, path.s[i] - 250), np.searchsorted(path.s, path.s[i] + 250)
            mass = float(hist[a:b].sum())
            stuck_mass = float(np.isin(idx, np.arange(a, b))[stuck[inside]].sum() / N) if inside.any() else 0.0
            near = [sn["type"] for sn in path.snags if a <= sn["i"] < b]
            points.append({"lon": float(path.lonlat[i, 0]), "lat": float(path.lonlat[i, 1]),
                           "km": round(path.s[i] / 1000, 2), "probability": round(mass, 3),
                           "stuck_probability": round(stuck_mass, 3), "features": sorted(set(near))})
            lo, hi_ = np.searchsorted(path.s, path.s[i] - 500), np.searchsorted(path.s, path.s[i] + 500)
            d[lo:hi_] = 0
        q = np.quantile(pos, [0.1, 0.5, 0.9]) / 1000
        out.append({
            "hours": hours,
            "median_km": round(float(q[1]), 2),
            "range_km": [round(float(q[0]), 2), round(float(q[2]), 2)],
            "stuck": round(float(stuck.mean()), 3),
            "submerged": round(float((sub & ~stuck).mean()), 3),
            "exited": round(float(exited.mean()), 3),
            "cells": cells,
            "points": points,
        })
    return out


def concat_paths(a: RiverPath, b: RiverPath) -> RiverPath:
    """İki bölgenin akış yollarını uç uca ekler (ör. Antakya çıkışı -> Samandağ'da denize).

    Düğüm indeksleri farklı ızgaralara ait olduğu için birleşik yolda yalnız mesafe, eğim, konum
    ve takılma noktaları anlamlıdır."""
    gap = float(np.hypot(*(a.lonlat[-1] - b.lonlat[0]) * [90000, 111000]))   # yaklaşık metre
    s = np.concatenate([a.s, a.s[-1] + gap + b.s])
    snags = list(a.snags) + [dict(sn, i=sn["i"] + len(a.s)) for sn in b.snags]
    return RiverPath(np.concatenate([a.nodes, b.nodes]), s, np.concatenate([a.slope, b.slope]),
                     np.concatenate([a.area_km2, b.area_km2]), np.vstack([a.lonlat, b.lonlat]), snags)
