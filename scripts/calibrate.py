"""Arazi örtüsü katsayılarını gerçek patikalara göre ayarlar (kalibrasyon) ve
ayrı bir test kümesinde sınar.

Neden: costmodel.py'deki katsayılar (orman 0.55, çalılık 0.65 ...) tahmine dayalı başlangıç
değerleridir. Burada, OSM patikalarını en iyi yeniden üreten katsayıları arıyoruz.

Yöntem:
  1. Bölge içinde kalan uygun patikalar rastgele ikiye bölünür: eğitim ve test.
     Test kümesi kalibrasyon sırasında HİÇ kullanılmaz (aşırı uyumu ölçmek için).
  2. Her patika için çevresinde küçük bir pencere (patika + 1 km pay) kesilir ve
     sadece o pencerede graf kurulur. Bu, tüm bölgeyi her seferinde çözmekten ~20 kat hızlıdır.
  3. Amaç fonksiyonu: eğitim patikalarında ortalama örtüşme yüzdesi (60 m tolerans).
  4. Koordinat iniş: her sınıfın katsayısı sırayla bir ızgarada denenir, en iyisi tutulur,
     iyileşme durana kadar tekrarlanır.
  5. Test kümesinde: Tobler, varsayılan arazi modeli, kalibre arazi modeli ve düz çizgi
     karşılaştırılır. Eşleştirilmiş Wilcoxon testi + bootstrap güven aralığı.

Kullanım:
    python scripts/calibrate.py data/antakya --train 200 --test 300 --out results/antakya
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
from rasterio.features import rasterize
from rasterio.warp import transform_geom
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.costmodel import LANDCOVER_FACTOR, CostParams  # noqa: E402
from app.graph import build_graph  # noqa: E402
from app.region import LANDCOVER, Region, load_region  # noqa: E402
from evaluate_models import straight_line  # noqa: E402

# Kalibre edilen sınıflar: bölgede anlamlı alan kaplayanlar. Su (80) geçilemez kalır.
CLASSES = [10, 20, 30, 40, 50, 60]
GRID = [round(x, 2) for x in np.arange(0.1, 1.01, 0.05)]
MARGIN_M = 1000.0


class Trail:
    """Bir patika ve çevresindeki pencere için önceden hesaplanmış her şey."""

    def __init__(self, region: Region, feature: dict, tolerance: float):
        geom = transform_geom("EPSG:4326", region.crs, feature["geometry"])
        xy = np.array(geom["coordinates"])
        self.osm_id = feature["properties"]["osm_id"]
        self.highway = feature["properties"]["highway"]
        self.length = float(np.hypot(*np.diff(xy, axis=0).T).sum())
        cols, rows = ~region.transform @ (xy[:, 0], xy[:, 1])
        m = int(MARGIN_M / region.cell_size)
        h, w = region.shape
        r0, r1 = max(0, int(rows.min()) - m), min(h, int(rows.max()) + m + 1)
        c0, c1 = max(0, int(cols.min()) - m), min(w, int(cols.max()) + m + 1)
        self.window = Region(
            {}, region.elevation[r0:r1, c0:c1], region.landcover[r0:r1, c0:c1],
            region.paths[r0:r1, c0:c1], region.transform @ _translation(c0, r0), region.crs)
        self.start = (int(rows[0]) - r0, int(cols[0]) - c0)
        self.end = (int(rows[-1]) - r0, int(cols[-1]) - c0)
        mask = rasterize([(geom, 1)], out_shape=self.window.shape,
                         transform=self.window.transform, all_touched=True, dtype="uint8")
        self.near = distance_transform_edt(mask == 0) * region.cell_size <= tolerance
        lc = region.landcover[r0:r1, c0:c1][mask.astype(bool)]
        self.landcover_share = {int(k): float(v) for k, v in
                                zip(*np.unique(lc, return_counts=True))}

    def overlap(self, params: CostParams) -> float | None:
        """Modelin rotasının yüzde kaçı patikaya yakın? Rota yoksa None."""
        from scipy.sparse.csgraph import dijkstra

        g = build_graph(self.window, params)
        s, e = g.node(*self.start), g.node(*self.end)
        dist, pred = dijkstra(g.forward, indices=s, return_predecessors=True)
        if not np.isfinite(dist[e]):
            return None
        path = [e]
        while path[-1] != s:
            path.append(int(pred[path[-1]]))
        rr, cc = g.rowcol(np.array(path))
        return float(self.near[rr, cc].mean() * 100)

    def straight_overlap(self) -> float:
        rr, cc, _ = straight_line(self.window, self.start, self.end)
        return float(self.near[rr, cc].mean() * 100)


def _translation(c0: int, r0: int):
    from rasterio.transform import Affine

    return Affine.translation(c0, r0)


def load_trails(region: Region, ways: dict, min_len: float, max_len: float, tolerance: float,
                highways: set[str] | None = None):
    out = []
    h, w = region.shape
    for f in ways["features"]:
        if f["properties"]["class"] not in (2, 3):
            continue
        if highways and f["properties"]["highway"] not in highways:
            continue
        geom = transform_geom("EPSG:4326", region.crs, f["geometry"])
        xy = np.array(geom["coordinates"])
        length = float(np.hypot(*np.diff(xy, axis=0).T).sum())
        if not (min_len <= length <= max_len):
            continue
        cols, rows = ~region.transform @ (xy[:, 0], xy[:, 1])
        if rows.min() < 0 or cols.min() < 0 or rows.max() >= h or cols.max() >= w:
            continue
        out.append(f)
    return out


def score(trails: list[Trail], params: CostParams) -> tuple[float, list[float | None]]:
    values = [t.overlap(params) for t in trails]
    ok = [v for v in values if v is not None]
    # Rota bulunamayan patika 0 puan alır (modeli geçilemezlik uydurmaya teşvik etmesin)
    return float(np.sum(ok) / len(values)), values


def factors_params(factors: dict) -> CostParams:
    return CostParams(model="arazi", use_paths=False,
                      landcover_factors=tuple(sorted(factors.items())))


def calibrate(train: list[Trail], log) -> tuple[dict, float]:
    factors = {c: LANDCOVER_FACTOR[c] if c != 50 else CostParams().rubble_factor for c in CLASSES}
    best, _ = score(train, factors_params(factors))
    log(f"Başlangıç (varsayılan katsayılar): eğitim ortalama örtüşme %{best:.2f}")
    for rnd in range(1, 6):
        improved = False
        for c in CLASSES:
            for v in GRID:
                if v == factors[c]:
                    continue
                trial = factors | {c: v}
                s, _ = score(train, factors_params(trial))
                if s > best + 0.05:  # gürültü eşiği
                    best, factors, improved = s, trial, True
            log(f"  tur {rnd}, {LANDCOVER[c][0]:<22} -> {factors[c]:.1f}   eğitim %{best:.2f}")
        if not improved:
            break
    return factors, best


def bootstrap_ci(diff: np.ndarray, n: int = 5000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    means = rng.choice(diff, (n, diff.size)).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("region_dir", type=Path)
    p.add_argument("--train", type=int, default=10_000)
    p.add_argument("--test", type=int, default=10_000)
    p.add_argument("--tolerance", type=float, default=60.0)
    p.add_argument("--min-length", type=float, default=800.0)
    p.add_argument("--max-length", type=float, default=6000.0)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--highway", default="", help="virgülle ayrılmış OSM highway değerleri, ör. path,footway")
    p.add_argument("--name", default="calibration", help="çıktı dosyalarının adı")
    a = p.parse_args()
    highways = {h.strip() for h in a.highway.split(",") if h.strip()} or None

    lines: list[str] = []

    def log(msg: str = "") -> None:
        print(msg, flush=True)
        lines.append(msg)

    t0 = time.time()
    region = load_region(a.region_dir)
    ways = json.loads((a.region_dir / "osm_ways.geojson").read_text(encoding="utf-8"))
    feats = load_trails(region, ways, a.min_length, a.max_length, a.tolerance, highways)
    if len(feats) < 40:
        sys.exit(f"Sadece {len(feats)} uygun patika var, kalibrasyon için en az 40 gerekli.")
    random.Random(a.seed).shuffle(feats)
    half = len(feats) // 2
    train_f, test_f = feats[:half][:a.train], feats[half:][:a.test]
    train = [Trail(region, f, a.tolerance) for f in train_f]
    test = [Trail(region, f, a.tolerance) for f in test_f]
    log(f"# Kalibrasyon: {region.meta.get('name')}")
    log()
    log(f"Uygun patika: {len(feats)}. Eğitim: {len(train)}, test: {len(test)} (ayrık kümeler, seed {a.seed}).")
    log(f"Patika türleri: {', '.join(sorted(highways)) if highways else 'tümü (track dahil)'}.")
    log(f"Tolerans {a.tolerance:.0f} m, uzunluk {a.min_length:.0f}-{a.max_length:.0f} m. Modeller OSM yollarını görmüyor.")
    log()
    log("## Eğitim (koordinat iniş)")
    log("```")
    factors, train_best = calibrate(train, log)
    log("```")
    log()
    log("| Sınıf | Varsayılan | Kalibre |")
    log("|---|---|---|")
    for c in CLASSES:
        default = LANDCOVER_FACTOR[c] if c != 50 else CostParams().rubble_factor
        log(f"| {LANDCOVER[c][0]} | {default:.2f} | {factors[c]:.2f} |")

    log()
    log("## Test kümesi")
    models = {
        "tobler": CostParams(model="tobler", use_paths=False),
        "arazi_varsayilan": CostParams(model="arazi", use_paths=False),
        "arazi_kalibre": factors_params(factors),
    }
    results = {name: score(test, prm)[1] for name, prm in models.items()}
    results["duz_cizgi"] = [t.straight_overlap() for t in test]
    log()
    log("| Model | Ortalama örtüşme % | Medyan % | Rota yok |")
    log("|---|---|---|---|")
    for name, vals in results.items():
        v = np.array([x if x is not None else 0.0 for x in vals])
        miss = sum(x is None for x in vals)
        log(f"| {name} | {v.mean():.1f} | {np.median(v):.1f} | {miss} |")

    from scipy.stats import wilcoxon

    def arr(name):
        return np.array([x if x is not None else 0.0 for x in results[name]])

    log()
    log("Eşleştirilmiş karşılaştırmalar (test kümesi, örtüşme farkı, yüzde puan):")
    log()
    log("| Karşılaştırma | Ort. fark | %95 GA (bootstrap) | Daha iyi / eşit / daha kötü | Wilcoxon p |")
    log("|---|---|---|---|---|")
    for a_name, b_name in (("arazi_kalibre", "tobler"), ("arazi_kalibre", "arazi_varsayilan"),
                           ("arazi_varsayilan", "tobler"), ("tobler", "duz_cizgi")):
        d = arr(a_name) - arr(b_name)
        lo, hi = bootstrap_ci(d)
        nz = d[d != 0]
        pval = wilcoxon(nz).pvalue if nz.size >= 10 else float("nan")
        log(f"| {a_name} − {b_name} | {d.mean():+.2f} | [{lo:+.2f}, {hi:+.2f}] | "
            f"{(d > 0).sum()} / {(d == 0).sum()} / {(d < 0).sum()} | {pval:.3g} |")
    log()
    log(f"Eğitim skoru (kalibre): %{train_best:.2f}. Süre: {(time.time() - t0) / 60:.1f} dk.")

    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / f"{a.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (a.out / f"{a.name}_factors.json").write_text(
        json.dumps({str(k): v for k, v in factors.items()}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
