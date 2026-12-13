"""Kayıp kişi davranışı (Lost Person Behavior) tabanlı olasılık haritası ve arama sektörleri.

Arama-kurtarmada kayıp kişinin son görüldüğü nokta (IPP, Initial Planning Point) ile
bulunduğu yer arasındaki mesafe, kişi türüne göre istatistiksel olarak bilinir (ISRID,
International Search & Rescue Incident Database, R. Koester). Bu istatistikler genelde
yüzdelik (%25, %50, %75, %95) mesafeler olarak verilir.

Bu modül:
  1. Yüzdelik mesafelere log-normal dağılım uydurur.
  2. Her piksel için olasılık hesaplar. İki mod vardır:
     * "mesafe": klasik ISRID yaklaşımı, kuş uçuşu mesafe halkaları.
     * "arazi":  mesafe yerine "eşdeğer yürüme mesafesi" kullanılır: IPP'den yürüme süresi x
                 düz zemin hızı. Böylece dik yamacın arkası, aynı kuş uçuşu mesafedeki düz
                 vadiden daha düşük olasılık alır. Bu, projenin kendi önerisidir ve ISRID
                 verisiyle doğrulanmamıştır.
  3. Olasılık kütlesinin %95'ini içeren alanı k-ortalamalar ile N arama sektörüne böler ve her
     sektörün olasılığını (POA, Probability of Area) verir.
"""
import numpy as np
from scipy.cluster.vq import kmeans2
from scipy.stats import norm

from .analysis import AnalysisError
from .graph import CostGraph
from .region import Region

# Yüzdelik mesafeler (km): %25, %50, %75, %95. Ilıman iklim, dağlık arazi.
PROFILES = {
    "yuruyucu": {
        "name": "Yürüyüşçü (dağlık)",
        "quantiles_km": [1.0, 2.9, 5.1, 12.0],
        "source": "Koester, ICAR 2025 sunumu, ISRID 2.0, hiker / temperate / mountainous",
    },
    "demans": {
        "name": "Demans hastası (dağlık)",
        "quantiles_km": [0.16, 0.97, 2.57, 11.27],
        "source": "Koester, ICAR 2025 sunumu, ISRID 2.0, dementia / temperate / mountainous "
                  "(mil değerlerinden çevrildi)",
    },
}
PERCENTILES = np.array([0.25, 0.50, 0.75, 0.95])
FLAT_SPEED_MS = 5.04 / 3.6  # Tobler, düz zemin


def fit_lognormal(quantiles_km) -> tuple[float, float]:
    """Yüzdelik değerlere log-normal (mu, sigma) uydurur: ln(q) = mu + sigma * z."""
    q = np.asarray(quantiles_km, dtype=float)
    if q.shape != (4,) or np.any(q <= 0) or np.any(np.diff(q) <= 0):
        raise AnalysisError("dört artan, pozitif yüzdelik mesafe gerekli (%25, %50, %75, %95)")
    z = norm.ppf(PERCENTILES)
    sigma, mu = np.polyfit(z, np.log(q), 1)
    return float(mu), float(sigma)


def probability_map(region: Region, graph: CostGraph | None, ipp, quantiles_km,
                    mode: str = "arazi") -> tuple[np.ndarray, dict]:
    """Her piksel için kayıp kişinin orada olma olasılığı (toplamı 1)."""
    r0, c0 = region.lonlat_to_rowcol(*ipp)
    if not region.contains(r0, c0):
        raise AnalysisError("nokta pilot bölgenin dışında")
    mu, sigma = fit_lognormal(quantiles_km)
    h, w = region.shape
    yy, xx = np.mgrid[:h, :w]
    euclid_km = np.hypot(yy - r0, xx - c0) * region.cell_size / 1000

    if mode == "arazi":
        if graph is None:
            raise AnalysisError("arazi modu için maliyet grafı gerekli")
        times = graph.travel_times(graph.node(r0, c0)).reshape(h, w)
        d_km = times * FLAT_SPEED_MS / 1000
    elif mode == "mesafe":
        d_km = euclid_km.astype(float)
    else:
        raise AnalysisError("mod 'arazi' ya da 'mesafe' olmalı")

    # Halka yoğunluğu: f(d) / (2πd). Merkez pikselde sonsuza gitmesin diye d alt sınırla kırpılır.
    d = np.maximum(d_km, region.cell_size / 2000)
    pdf = np.exp(-((np.log(d) - mu) ** 2) / (2 * sigma ** 2)) / (d * sigma * np.sqrt(2 * np.pi))
    density = pdf / (2 * np.pi * d)
    density[~np.isfinite(d_km)] = 0
    density[region.landcover == 80] = 0
    total = density.sum()
    if total <= 0:
        raise AnalysisError("olasılık hesaplanamadı (nokta geçilemez arazide olabilir)")
    prob = density / total

    # Bölge sınırının dışında kalan kütle: kuş uçuşu modelde bilinir, bilgi olarak verilir
    q_edge = min(euclid_km[0, :].min(), euclid_km[-1, :].min(),
                 euclid_km[:, 0].min(), euclid_km[:, -1].min())
    inside = float(norm.cdf((np.log(q_edge) - mu) / sigma))
    stats = {"mu": round(mu, 3), "sigma": round(sigma, 3),
             "median_km": round(float(np.exp(mu)), 2),
             "mass_inside_region_percent": round(inside * 100, 1),
             "edge_distance_km": round(float(q_edge), 2)}
    return prob, stats


def sectors(region: Region, prob: np.ndarray, k: int, mass: float = 0.95, seed: int = 0):
    """Olasılığın en yüksek, toplamı `mass` olan alanını k sektöre böler."""
    flat = prob.ravel()
    order = np.argsort(-flat)
    cum = np.cumsum(flat[order])
    n_keep = int(np.searchsorted(cum, mass)) + 1
    keep = np.zeros(flat.size, bool)
    keep[order[:n_keep]] = True
    keep = keep.reshape(prob.shape)

    pts = np.argwhere(keep)
    rng = np.random.default_rng(seed)
    w = prob[keep] / prob[keep].sum()
    sample = pts[rng.choice(len(pts), size=min(6000, len(pts) * 4), p=w)].astype(float)
    k = max(1, min(k, len(pts)))
    centroids, _ = kmeans2(sample, k, seed=seed, minit="++")
    d2 = ((pts[:, None, :] - centroids[None, :, :]) ** 2).sum(-1)
    lab = d2.argmin(1)
    labels = np.full(prob.shape, -1, int)
    labels[keep] = lab

    out = []
    cell_km2 = region.cell_size ** 2 / 1e6
    for i in range(k):
        m = labels == i
        if not m.any():
            continue
        poa = float(prob[m].sum())
        area = float(m.sum() * cell_km2)
        cy, cx = np.argwhere(m).mean(0)
        lon, lat = region.rowcol_to_lonlat(cy, cx)
        out.append({"id": i, "poa_percent": round(poa * 100, 1), "area_km2": round(area, 2),
                    "density_percent_per_km2": round(poa * 100 / area, 2),
                    "lon": round(float(lon), 6), "lat": round(float(lat), 6)})
    # Öncelik: birim alandaki olasılık (arama verimi) en yüksek sektör önce
    out.sort(key=lambda s: -s["density_percent_per_km2"])
    for rank, s in enumerate(out, 1):
        s["priority"] = rank
    return labels, out
