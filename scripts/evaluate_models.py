"""Araştırma deneyi: maliyet modelleri gerçek patikaları ne kadar iyi tahmin ediyor?

Fikir: OpenStreetMap'teki patika ve toprak yollar, insanların arazide gerçekten
yürüdüğü güzergahlardır. Bir patikanın iki ucunu alıp modele "buradan oraya en iyi
yolu bul" diyoruz, ama modelin OSM yollarını görmesine izin VERMİYORUZ (use_paths=False).
Model sadece eğim ve arazi örtüsüne bakarak gerçek patikaya ne kadar yakın bir rota
buluyorsa, araziyi o kadar iyi modelliyor demektir.

Ölçütler (her patika için):
  * overlap_pct:     modelin rotasının, gerçek patikaya tolerance metreden yakın kısmının yüzdesi
  * mean_dev_m:      rotanın patikaya ortalama uzaklığı (metre)
  * length_ratio:    rota uzunluğu / patika uzunluğu

Kullanım (önce prepare_region.py OSM ile çalıştırılmış olmalı):
    python scripts/evaluate_models.py data/antakya --samples 200 --out results/antakya
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

import numpy as np
from rasterio.features import rasterize
from rasterio.warp import transform_geom
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.costmodel import CostParams  # noqa: E402
from app.graph import GraphCache  # noqa: E402
from app.region import load_region, slope_degrees  # noqa: E402
from app.routing import RouteError, find_route  # noqa: E402

# Karşılaştırılan model varyantları. İstenirse buraya yenileri eklenir.
VARIANTS = {
    "tobler": CostParams(model="tobler", use_paths=False),
    "arazi": CostParams(model="arazi", use_paths=False),
    "arazi_egim30": CostParams(model="arazi", use_paths=False, max_slope_deg=30),
}


def trail_candidates(ways: dict, region, min_len: float, max_len: float,
                     highways: set[str] | None) -> list[dict]:
    """Uzunluğu uygun, tamamen bölge içinde kalan patika (3) ve toprak yol (2) parçaları."""
    out = []
    for f in ways["features"]:
        props = f["properties"]
        if props["class"] not in (2, 3) or (highways and props["highway"] not in highways):
            continue
        geom = transform_geom("EPSG:4326", region.crs, f["geometry"])
        xy = np.array(geom["coordinates"])
        length = float(np.hypot(*np.diff(xy, axis=0).T).sum())
        if not (min_len <= length <= max_len):
            continue
        cols, rows = ~region.transform @ (xy[:, 0], xy[:, 1])
        if not all(region.contains(int(r), int(c)) for r, c in zip(rows, cols)):
            continue
        rc = np.column_stack([rows, cols]).astype(int)
        out.append({"feature": f, "geom": geom, "length": length, "rc": rc})
    return out


def straight_line(region, a_rc, b_rc):
    """Kıyas tabanı: iki uç arasındaki düz çizginin pikselleri."""
    n = int(max(abs(b_rc[0] - a_rc[0]), abs(b_rc[1] - a_rc[1]))) + 1
    t = np.linspace(0, 1, n)
    rows = np.rint(a_rc[0] + t * (b_rc[0] - a_rc[0])).astype(int)
    cols = np.rint(a_rc[1] + t * (b_rc[1] - a_rc[1])).astype(int)
    xy = np.column_stack([rows, cols]) * region.cell_size
    z = region.elevation[rows, cols]
    length = float(np.hypot(np.hypot(*np.diff(xy, axis=0).T), np.diff(z)).sum())
    return rows, cols, length


def slope_band(mean_slope: float) -> str:
    return "düz (<5°)" if mean_slope < 5 else "orta (5-15°)" if mean_slope < 15 else "dik (>15°)"


def evaluate(region_dir: Path, samples: int, tolerance: float, min_len: float, max_len: float,
             seed: int, out_dir: Path, highways: set[str] | None = None) -> None:
    region = load_region(region_dir)
    ways_file = region_dir / "osm_ways.geojson"
    if not ways_file.exists():
        sys.exit(f"{ways_file} yok. prepare_region.py'yi OSM ile (--no-osm olmadan) çalıştırın.")
    ways = json.loads(ways_file.read_text(encoding="utf-8"))
    cands = trail_candidates(ways, region, min_len, max_len, highways)
    slope = slope_degrees(region.elevation, region.cell_size)
    if not cands:
        sys.exit("Uygun uzunlukta patika bulunamadı.")
    random.Random(seed).shuffle(cands)
    cands = cands[:samples]
    print(f"{len(cands)} patika test edilecek ({min_len:.0f}-{max_len:.0f} m)")

    graphs = GraphCache(region, size=len(VARIANTS))
    rows = []
    for i, c in enumerate(cands, 1):
        coords = c["feature"]["geometry"]["coordinates"]
        start, end = coords[0], coords[-1]
        # Bu patikanın piksellerine olan uzaklık haritası
        mask = rasterize([(c["geom"], 1)], out_shape=region.shape, transform=region.transform,
                         all_touched=True, dtype="uint8")
        dist_to_trail = distance_transform_edt(mask == 0) * region.cell_size
        trail_slope = float(slope[c["rc"][:, 0], c["rc"][:, 1]].mean())
        base = {"trail": c["feature"]["properties"]["osm_id"],
                "highway": c["feature"]["properties"]["highway"],
                "trail_length_m": round(c["length"], 1),
                "trail_slope_deg": round(trail_slope, 1),
                "slope_band": slope_band(trail_slope)}
        candidates = {}
        for name, params in VARIANTS.items():
            try:
                r = find_route(region, graphs.get(params), [start, end])
                candidates[name] = (r.rows, r.cols, r.stats["distance_m"])
            except RouteError as exc:
                rows.append(base | {"model": name, "error": str(exc)})
        candidates["duz_cizgi"] = straight_line(region, c["rc"][0], c["rc"][-1])
        for name, (rr, cc, length) in candidates.items():
            d = dist_to_trail[rr, cc]
            rows.append(base | {
                "model": name,
                "route_length_m": round(length, 1),
                "length_ratio": round(length / c["length"], 3),
                "overlap_pct": round(float((d <= tolerance).mean() * 100), 1),
                "mean_dev_m": round(float(d.mean()), 1),
                "error": "",
            })
        if i % 20 == 0:
            print(f"  {i}/{len(cands)}")

    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "results.csv", "w", newline="", encoding="utf-8") as fh:
        fields = ["trail", "highway", "slope_band", "trail_slope_deg", "model", "trail_length_m", "route_length_m",
                  "length_ratio", "overlap_pct", "mean_dev_m", "error"]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    lines = [f"# Model karşılaştırması: {region.meta.get('name')}", "",
             f"Patika sayısı: {len(cands)}, tolerans: {tolerance:.0f} m, uzunluk: {min_len:.0f}-{max_len:.0f} m", "",
             "| Model | Örtüşme % (medyan) | Örtüşme % (ort.) | Ort. sapma m (medyan) | Uzunluk oranı (medyan) | Hata |",
             "|---|---|---|---|---|---|"]
    models = [*VARIANTS, "duz_cizgi"]
    for name in models:
        ok = [r for r in rows if r["model"] == name and not r["error"]]
        err = sum(1 for r in rows if r["model"] == name and r["error"])
        if not ok:
            lines.append(f"| {name} | - | - | - | - | {err} |")
            continue
        ov = np.array([r["overlap_pct"] for r in ok])
        dev = np.array([r["mean_dev_m"] for r in ok])
        lr = np.array([r["length_ratio"] for r in ok])
        lines.append(f"| {name} | {np.median(ov):.1f} | {ov.mean():.1f} | {np.median(dev):.0f} | "
                     f"{np.median(lr):.2f} | {err} |")

    lines += ["", "Eğim bandına göre medyan örtüşme % (patika sayısı):", "",
              "| Bant | n | " + " | ".join(models) + " |", "|---|---|" + "---|" * len(models)]
    for band in ("düz (<5°)", "orta (5-15°)", "dik (>15°)"):
        cells = []
        n = len({r["trail"] for r in rows if r.get("slope_band") == band})
        for name in models:
            ov = [r["overlap_pct"] for r in rows if r["model"] == name and r.get("slope_band") == band and not r["error"]]
            cells.append(f"{np.median(ov):.1f}" if ov else "-")
        lines.append(f"| {band} | {n} | " + " | ".join(cells) + " |")

    # Eşleştirilmiş karşılaştırma: aynı patikada arazi modeli tobler'den iyi mi?
    by_trail = {}
    for r in rows:
        if not r["error"]:
            by_trail.setdefault(r["trail"], {})[r["model"]] = r["overlap_pct"]
    pairs = [(v["arazi"], v["tobler"]) for v in by_trail.values() if "arazi" in v and "tobler" in v]
    if len(pairs) >= 10:
        from scipy.stats import wilcoxon

        a, t = np.array(pairs).T
        stat = wilcoxon(a, t)
        lines += ["", f"Eşleştirilmiş test (arazi vs tobler, örtüşme %): {len(pairs)} patika, "
                  f"arazi daha iyi: {(a > t).sum()}, eşit: {(a == t).sum()}, daha kötü: {(a < t).sum()}. "
                  f"Wilcoxon p = {stat.pvalue:.4g}"]
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("region_dir", type=Path)
    p.add_argument("--samples", type=int, default=200)
    p.add_argument("--tolerance", type=float, default=60.0)
    p.add_argument("--min-length", type=float, default=800.0)
    p.add_argument("--max-length", type=float, default=6000.0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--highway", default="", help="virgülle ayrılmış OSM highway değerleri, ör. path,footway")
    a = p.parse_args()
    hw = {h.strip() for h in a.highway.split(",") if h.strip()} or None
    evaluate(a.region_dir, a.samples, a.tolerance, a.min_length, a.max_length, a.seed, a.out, hw)
