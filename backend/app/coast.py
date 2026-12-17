"""Denizde kaybolan kişi: akıntı + rüzgâr (leeway) ile yüzey sürüklenmesi (kıyı modülü).

Arama-kurtarmada denizde sürüklenme, nesnenin iki kuvvetle taşındığı kabul edilerek hesaplanır:
  1. Yüzey akıntısı (deniz suyu nesneyi taşır),
  2. Rüzgârın suyun üstünde kalan kısma etkisi: "leeway". Leeway, rüzgâr hızının küçük bir
     yüzdesidir ve nesne türüne göre değişir. Suda kişi (PIW) için rüzgâr yönünde yaklaşık
     %0.5-1.5, rüzgâra dik ±%0.5 civarı alınır (ABD Sahil Güvenlik leeway deneylerine dayanan
     tablolar: Allen ve Plourde 1999, Breivik vd. 2011). Değerler kaba aralıklardır.

Akıntı ve rüzgâr internet varsa Open-Meteo'dan saatlik seri olarak alınır (Marine API: Meteo-France
SMOC yüzey akıntısı; hava tahmini: 10 m rüzgâr). Bölge içinde mekânsal olarak sabit kabul edilir
(tek nokta verisi): kıyıya yakın akıntı ayrıntısı, dalga kırılması ve gelgit yoktur.

Yöntem: Monte Carlo. Her parçacık kendi leeway katsayısı, akıntı hız/yön hatası ve rastgele
yürüyüşle (yatay türbülans difüzyonu) ilerler. Karaya değen parçacık kıyıya vurmuş sayılır.
Batmış ceset denizde de dibe iner; yüzeye çıkana kadar yerinde kaldığı varsayılır (dip akıntısı bilinmez),
yüzeye çıkış zamanı nehir modülündeki derece-gün kuralıyla aynıdır.
"""
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import label

from .region import Region


class CoastError(ValueError):
    pass


def sea_mask(region: Region) -> np.ndarray:
    """Deniz: yükseklik ~0 ve su/veri yok sınıfı, bölge kenarına bağlı büyük su kütlesi."""
    cached = getattr(region, "_sea", None)
    if cached is not None:
        return cached
    water = (region.elevation <= 0.5) & np.isin(region.landcover, (0, 80))
    lab, n = label(water)
    sea = np.zeros_like(water)
    if n:
        edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        sizes = np.bincount(lab.ravel())
        for k in edge:
            if k and sizes[k] > 10000:          # ~9 km²'den büyük, kenara değen su = deniz
                sea |= lab == k
    object.__setattr__(region, "_sea", sea)
    return sea


def has_sea(region: Region) -> bool:
    return bool(sea_mask(region).any())


@dataclass
class SeaParams:
    current_ms: list[float]       # saatlik seri (ya da tek değer), m/s
    current_dir: list[float]      # akıntının GİTTİĞİ yön, derece (0 = kuzey, saat yönü)
    wind_ms: list[float]          # 10 m rüzgâr hızı, m/s
    wind_dir: list[float]         # rüzgârın GELDİĞİ yön, derece (meteorolojik)
    floating: bool = True
    water_temp_c: float = 18.0
    hours: tuple = (1, 6, 24, 72)
    particles: int = 1000
    seed: int = 11


def _series(x, n):
    x = np.asarray(x, dtype=float)
    if x.size == 0:
        return np.zeros(n)
    return np.array([x[min(i, x.size - 1)] for i in range(n)])


def snap_to_sea(region: Region, lonlat, max_m: float = 2000.0) -> tuple[int, int, float]:
    sea = sea_mask(region)
    r, c = region.lonlat_to_rowcol(*lonlat)
    if not region.contains(r, c):
        raise CoastError("nokta bölgenin dışında")
    if sea[r, c]:
        return r, c, 0.0
    win = int(max_m / region.cell_size) + 1
    r0, c0 = max(0, r - win), max(0, c - win)
    sub = sea[r0:r + win + 1, c0:c + win + 1]
    if not sub.any():
        raise CoastError(f"noktanın {max_m / 1000:.0f} km yakınında deniz yok")
    rr, cc = np.nonzero(sub)
    d = np.hypot(rr + r0 - r, cc + c0 - c)
    i = int(np.argmin(d))
    return int(rr[i] + r0), int(cc[i] + c0), float(d[i]) * region.cell_size


def simulate_sea(region: Region, start_rc: tuple[int, int], p: SeaParams) -> dict:
    rng = np.random.default_rng(p.seed)
    sea = sea_mask(region)
    h, w = sea.shape
    cs = region.cell_size
    N = p.particles
    horizon = max(p.hours)
    nh = int(np.ceil(horizon)) + 1
    cur, cdir = _series(p.current_ms, nh), _series(p.current_dir, nh)
    wind, wdir = _series(p.wind_ms, nh), _series(p.wind_dir, nh)

    # Konum metre cinsinden (x doğu, y güney: satır yönü)
    x = np.full(N, (start_rc[1] + 0.5) * cs)
    y = np.full(N, (start_rc[0] + 0.5) * cs)
    dwl = rng.uniform(0.005, 0.015, N)            # rüzgâr yönünde leeway oranı
    cwl = rng.uniform(0.0, 0.005, N) * rng.choice([-1, 1], N)   # rüzgâra dik, işaret rastgele
    cur_err = rng.normal(1.0, 0.3, N).clip(0.3, 2.0)
    dir_err = np.radians(rng.normal(0, 20, N))
    K = 10.0                                       # yatay difüzyon m²/s (kıyı ölçeği, kaba)
    if p.floating:
        up_h = np.zeros(N)
    else:
        add = rng.uniform(60, 150, N)
        up_h = np.where(p.water_temp_c >= 4, add / max(p.water_temp_c, 0.1) * 24, np.inf)
    beached = np.zeros(N, bool)
    exited = np.zeros(N, bool)
    dt = 600.0
    t = 0.0
    snaps = {}
    hours_sorted = sorted(p.hours)
    hi = 0
    while hi < len(hours_sorted):
        t += dt
        th = t / 3600
        k = min(int(th), nh - 1)
        active = ~beached & ~exited & (th >= up_h)
        if active.any():
            a = np.radians(cdir[k]) + dir_err[active]
            u = cur[k] * cur_err[active] * np.sin(a)                 # doğu
            v = -cur[k] * cur_err[active] * np.cos(a)                # güney (satır artışı)
            wto = np.radians(wdir[k] + 180)                          # rüzgârın gittiği yön
            ue, vn = np.sin(wto), np.cos(wto)
            ws = wind[k]
            u = u + ws * (dwl[active] * ue + cwl[active] * vn)
            v = v - ws * (dwl[active] * vn - cwl[active] * ue)
            sig = np.sqrt(2 * K * dt)
            nx = x[active] + u * dt + rng.normal(0, sig, active.sum())
            ny = y[active] + v * dt + rng.normal(0, sig, active.sum())
            cc = np.floor(nx / cs).astype(int)
            rr = np.floor(ny / cs).astype(int)
            out = (rr < 0) | (rr >= h) | (cc < 0) | (cc >= w)
            land = np.zeros_like(out)
            land[~out] = ~sea[rr[~out], cc[~out]]
            idx = np.nonzero(active)[0]
            exited[idx[out]] = True
            beached[idx[land]] = True
            ok = ~out & ~land
            x[idx[ok]], y[idx[ok]] = nx[ok], ny[ok]
            # Karaya vuran parçacık kıyı hücresine konur (son deniz hücresinin ötesi)
            x[idx[land]], y[idx[land]] = nx[land], ny[land]
        while hi < len(hours_sorted) and th >= hours_sorted[hi] - 1e-9:
            snaps[hours_sorted[hi]] = (x.copy(), y.copy(), beached.copy(), exited.copy(), th < up_h)
            hi += 1
    return {"snapshots": snaps, "start": start_rc, "N": N}


def summarize_sea(region: Region, sim: dict, bin_m: float = 300.0, top: int = 5) -> list[dict]:
    cs = region.cell_size
    h, w = region.shape
    r0, c0 = sim["start"]
    x0, y0 = (c0 + 0.5) * cs, (r0 + 0.5) * cs
    N = sim["N"]
    out = []
    for hours, (x, y, beached, exited, sunk) in sorted(sim["snapshots"].items()):
        inside = ~exited
        dist = np.hypot(x - x0, y - y0)[inside] / 1000
        # Yoğunluk ızgarası (bin_m)
        nb_r, nb_c = int(np.ceil(h * cs / bin_m)), int(np.ceil(w * cs / bin_m))
        br = np.clip((y[inside] / bin_m).astype(int), 0, nb_r - 1)
        bc = np.clip((x[inside] / bin_m).astype(int), 0, nb_c - 1)
        grid = np.zeros((nb_r, nb_c))
        np.add.at(grid, (br, bc), 1.0 / N)
        bins = [[*_bin_lonlat(region, r, c, bin_m), round(float(grid[r, c]), 4)]
                for r, c in zip(*np.nonzero(grid))]
        points = []
        g = grid.copy()
        for _ in range(top):
            r, c = np.unravel_index(int(np.argmax(g)), g.shape)
            if g[r, c] <= 0:
                break
            win = (slice(max(0, r - 2), r + 3), slice(max(0, c - 2), c + 3))
            in_win = (np.abs(br - r) <= 2) & (np.abs(bc - c) <= 2)
            lon, lat = _bin_lonlat(region, r, c, bin_m)
            points.append({"lon": lon, "lat": lat, "probability": round(float(grid[win].sum()), 3),
                           "beached": round(float(beached[inside][in_win].sum() / N), 3)})
            g[max(0, r - 3):r + 4, max(0, c - 3):c + 4] = 0
        q = np.quantile(dist, [0.1, 0.5, 0.9]) if dist.size else np.zeros(3)
        out.append({
            "hours": hours,
            "median_km": round(float(q[1]), 2),
            "range_km": [round(float(q[0]), 2), round(float(q[2]), 2)],
            "beached": round(float(beached.mean()), 3),
            "exited": round(float(exited.mean()), 3),
            "sunk": round(float((sunk & ~exited).mean()), 3),
            "bins": bins,
            "bin_m": bin_m,
            "points": points,
        })
    return out


def _bin_lonlat(region: Region, r: int, c: int, bin_m: float):
    cs = region.cell_size
    lon, lat = region.rowcol_to_lonlat((r + 0.5) * bin_m / cs - 0.5, (c + 0.5) * bin_m / cs - 0.5)
    return round(float(lon), 6), round(float(lat), 6)
