"""Araştırma deneyi 2: GPS izlerinden ölçülen yürüme hızlarıyla modelleri doğrudan sınar.

OSM patika deneyi sadece "güzergah seçimini" ölçüyordu. Bu deney "hızı" ölçer: aynı eğim ve
arazi örtüsünde insanlar gerçekte ne hızla yürüyor, modeller ne tahmin ediyor?

Adımlar:
  1. data/<bölge>/gps/*.gpx içindeki zaman damgalı iz parçaları okunur.
  2. Her parça ~50 m'lik adımlara bölünür. Her adımın yatay mesafesi, süresi ve DEM'den
     yükseklik farkı (GPS yüksekliği gürültülü olduğu için kullanılmaz) hesaplanır.
  3. Yürüyüş filtresi: parçanın medyan hızı 0.5-6.5 km/s, %95'lik hızı < 10 km/s olmalı
     (araç, bisiklet ve uzun duraklamalar elenir). Adım hızı 0.2-8 km/s olmalı.
  4. İzler rastgele ikiye bölünür (aynı izin adımları aynı kümede kalır):
       eğitim: arazi örtüsü ve yol katsayıları = medyan(gözlenen hız / yönlü Tobler hızı)
       test:   modeller karşılaştırılır.
  5. Ölçütler (test): log hız hatasının medyanı (MdAE, |ln(v_gerçek / v_model)|), sistematik
     sapma (medyan ln oranı) ve parça bazında toplam süre hatası.

Kullanım:
    python scripts/evaluate_speed.py data/antakya --out results/antakya
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import gpxpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.costmodel import LANDCOVER_FACTOR, PATH_FACTOR, tobler_kmh  # noqa: E402
from app.region import LANDCOVER, PATH_NAMES, load_region  # noqa: E402

STEP_M = 50.0
MAX_STEP_S = 300.0


def load_segments(gps_dir: Path):
    """(iz kimliği, [(boylam, enlem, unix_sn), ...]) listesi. Sayfalar arasında bölünmüş izler
    ayrı parça sayılır; bu, sonucu etkilemez."""
    segs = []
    for f in sorted(gps_dir.glob("*.gpx")):
        try:
            gpx = gpxpy.parse(f.read_text(encoding="utf-8", errors="replace"))
        except Exception as exc:
            print(f"  atlandı {f.name}: {exc}")
            continue
        for ti, trk in enumerate(gpx.tracks):
            key = trk.link or trk.name or f"{f.stem}-{ti}"
            for seg in trk.segments:
                pts = [(p.longitude, p.latitude, p.time.timestamp()) for p in seg.points if p.time]
                if len(pts) >= 5:
                    segs.append((key, pts))
    return segs


def steps_for_segment(region, pts):
    """Bir parçayı ~STEP_M'lik adımlara böler. Her adım: (dx, dz, dt, lc, path)."""
    lon, lat, t = map(np.array, zip(*pts))
    x, y = region._to_utm.transform(lon, lat)
    cols = ((x - region.transform.c) / region.transform.a).astype(int)
    rows = ((y - region.transform.f) / region.transform.e).astype(int)
    h, w = region.shape
    inside = (rows >= 0) & (rows < h) & (cols >= 0) & (cols < w)
    out = []
    i = 0
    while i < len(pts) - 1:
        if not inside[i]:
            i += 1
            continue
        j, d = i, 0.0
        while j < len(pts) - 1 and d < STEP_M:
            j += 1
            if not inside[j]:
                break
            d += float(np.hypot(x[j] - x[j - 1], y[j] - y[j - 1]))
        if not inside[j] or d < STEP_M * 0.6:
            i = j + 1
            continue
        dt = t[j] - t[i]
        if 0 < dt <= MAX_STEP_S:
            dz = region.elevation[rows[j], cols[j]] - region.elevation[rows[i], cols[i]]
            m = (i + j) // 2
            out.append((d, float(dz), float(dt), int(region.landcover[rows[m], cols[m]]),
                        int(region.paths[rows[m], cols[m]])))
        i = j
    return out


def is_walking(steps) -> bool:
    if len(steps) < 5:
        return False
    v = np.array([s[0] / s[2] * 3.6 for s in steps])
    return 0.5 <= np.median(v) <= 6.5 and np.percentile(v, 95) < 10


def predict(samples, model, lc_factor=None, path_factor=None):
    d, dz, dt, lc, pc = samples.T
    g = dz / d
    if model == "tobler":
        return tobler_kmh(g, directional=False)
    v = tobler_kmh(g, directional=True)
    if model == "yonlu_tobler":
        return v
    lcf = np.array([lc_factor.get(int(c), 1.0) for c in lc])
    pcf = np.array([path_factor.get(int(c), np.nan) if c > 0 else np.nan for c in pc])
    f = np.where(np.isnan(pcf), lcf, pcf)
    # Sıfır katsayı (su) hız ölçümünde anlamsız: GPS izi oradan geçtiyse köprü vardır
    return v * np.maximum(f, 0.1)


def metrics(samples, seg_ids, pred_kmh):
    obs = samples[:, 0] / samples[:, 2] * 3.6
    err = np.log(obs / pred_kmh)
    # Parça bazında süre: tahmin edilen toplam süre / gerçek toplam süre
    t_pred = samples[:, 0] / (pred_kmh / 3.6)
    ratios = []
    for sid in np.unique(seg_ids):
        m = seg_ids == sid
        ratios.append(t_pred[m].sum() / samples[m, 2].sum())
    ratios = np.array(ratios)
    return {
        "mdae_log": float(np.median(np.abs(err))),
        "bias_log": float(np.median(err)),
        "time_err_median_pct": float(np.median(np.abs(ratios - 1)) * 100),
        "time_ratio_median": float(np.median(ratios)),
    }


def fit_factors(samples, min_n=30):
    """Eğitim kümesinden arazi örtüsü ve yol katsayıları: medyan(gözlenen / yönlü Tobler)."""
    d, dz, dt, lc, pc = samples.T
    ratio = (d / dt * 3.6) / tobler_kmh(dz / d, True)
    lc_f, path_f, counts = {}, {}, {}
    off = pc == 0
    for code in np.unique(lc[off]).astype(int):
        m = off & (lc == code)
        counts[f"lc{code}"] = int(m.sum())
        if m.sum() >= min_n:
            lc_f[code] = float(np.median(ratio[m]))
    for cls in (1, 2, 3):
        m = pc == cls
        counts[f"path{cls}"] = int(m.sum())
        if m.sum() >= min_n:
            path_f[cls] = float(np.median(ratio[m]))
    return lc_f, path_f, counts


def bootstrap_diff(a, b, n=3000, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (n, len(a)))
    diffs = np.median(a[idx], axis=1) - np.median(b[idx], axis=1)
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("region_dir", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--seed", type=int, default=11)
    a = p.parse_args()

    region = load_region(a.region_dir)
    gps_dir = a.region_dir / "gps"
    if not gps_dir.exists():
        sys.exit(f"{gps_dir} yok. Önce fetch_gps_traces.py çalıştırın.")
    segs = load_segments(gps_dir)
    print(f"{len(segs)} zaman damgalı parça okundu")

    rows, seg_ids, trace_ids = [], [], []
    walking = 0
    for sid, (key, pts) in enumerate(segs):
        st = steps_for_segment(region, pts)
        if not is_walking(st):
            continue
        walking += 1
        for s in st:
            v = s[0] / s[2] * 3.6
            if 0.2 <= v <= 8:
                rows.append(s)
                seg_ids.append(sid)
                trace_ids.append(key)
    lines = [f"# Hız doğrulaması (GPS izleri): {region.meta.get('name')}", ""]

    def log(m=""):
        print(m)
        lines.append(m)

    if len(rows) < 200:
        log(f"Yetersiz veri: {walking} yürüyüş parçası, {len(rows)} adım. En az 200 adım gerekli.")
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "speed.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return

    samples = np.array(rows, float)
    seg_ids = np.array(seg_ids)
    traces = sorted(set(trace_ids))
    random.Random(a.seed).shuffle(traces)
    train_set = set(traces[: len(traces) // 2])
    is_train = np.array([t in train_set for t in trace_ids])
    tr, te = samples[is_train], samples[~is_train]
    log(f"Toplam {len(segs)} parça, {walking} tanesi yürüyüş filtresini geçti. {len(samples)} adım (~{STEP_M:.0f} m).")
    log(f"İzler ikiye bölündü: eğitim {is_train.sum()} adım ({len(train_set)} iz), "
        f"test {(~is_train).sum()} adım ({len(traces) - len(train_set)} iz).")
    if len(te) < 100 or len(tr) < 100:
        log("Uyarı: kümelerden biri 100 adımdan küçük, sonuçlar güvenilir değil.")

    lc_f, path_f, counts = fit_factors(tr)
    log("")
    log("## Eğitimden öğrenilen katsayılar (gözlenen hız / yönlü Tobler, medyan)")
    log("")
    log("| Zemin | Adım (eğitim) | Varsayılan | Öğrenilen |")
    log("|---|---|---|---|")
    for code, (name, _) in LANDCOVER.items():
        n = counts.get(f"lc{code}", 0)
        if n:
            log(f"| {name} | {n} | {LANDCOVER_FACTOR.get(code, 1.0):.2f} | "
                f"{lc_f[code]:.2f} |" if code in lc_f else f"| {name} | {n} | {LANDCOVER_FACTOR.get(code, 1.0):.2f} | (az veri) |")
    for cls in (1, 2, 3):
        n = counts.get(f"path{cls}", 0)
        if n:
            val = f"{path_f[cls]:.2f}" if cls in path_f else "(az veri)"
            log(f"| {PATH_NAMES[cls]} | {n} | {PATH_FACTOR[cls]:.2f} | {val} |")

    default_lc = dict(LANDCOVER_FACTOR) | {50: 1.0}  # hız ölçümü: enkaz cezası yok (normal zaman)
    models = {
        "tobler": predict(te, "tobler"),
        "yonlu_tobler": predict(te, "yonlu_tobler"),
        "arazi_varsayilan": predict(te, "arazi", default_lc, PATH_FACTOR),
        "arazi_ogrenilen": predict(te, "arazi", default_lc | lc_f, PATH_FACTOR | path_f),
    }
    seg_te = seg_ids[~is_train]
    res = {k: metrics(te, seg_te, v) for k, v in models.items()}
    log("")
    log("## Test kümesi")
    log("")
    log("| Model | Medyan mutlak log hata | Sistematik sapma (gerçek/model) | Parça süre hatası (medyan) |")
    log("|---|---|---|---|")
    for k, m in res.items():
        log(f"| {k} | {m['mdae_log']:.3f} | x{np.exp(m['bias_log']):.2f} | %{m['time_err_median_pct']:.1f} |")

    obs = te[:, 0] / te[:, 2] * 3.6
    abs_err = {k: np.abs(np.log(obs / v)) for k, v in models.items()}
    log("")
    log("Eşleştirilmiş fark (medyan mutlak log hata, negatif = ilk model daha iyi), %95 bootstrap GA:")
    log("")
    for x, y in (("yonlu_tobler", "tobler"), ("arazi_varsayilan", "yonlu_tobler"),
                 ("arazi_ogrenilen", "yonlu_tobler"), ("arazi_ogrenilen", "arazi_varsayilan")):
        lo, hi = bootstrap_diff(abs_err[x], abs_err[y])
        d = float(np.median(abs_err[x]) - np.median(abs_err[y]))
        log(f"- {x} − {y}: {d:+.3f} [{lo:+.3f}, {hi:+.3f}]")

    # Eğime göre gözlenen hız tablosu (raporda grafik için)
    g = te[:, 1] / te[:, 0]
    bins = [-0.4, -0.2, -0.1, -0.03, 0.03, 0.1, 0.2, 0.4]
    log("")
    log("## Eğime göre medyan hız (test, km/s)")
    log("")
    log("| Eğim aralığı | n | Gözlenen | Yönlü Tobler |")
    log("|---|---|---|---|")
    for lo_, hi_ in zip(bins[:-1], bins[1:]):
        m = (g >= lo_) & (g < hi_)
        if m.sum() >= 10:
            log(f"| {lo_:+.2f} .. {hi_:+.2f} | {m.sum()} | {np.median(obs[m]):.2f} | "
                f"{np.median(models['yonlu_tobler'][m]):.2f} |")

    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "speed.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (a.out / "speed_factors.json").write_text(json.dumps(
        {"landcover": {str(k): v for k, v in lc_f.items()}, "paths": {str(k): v for k, v in path_f.items()},
         "counts": counts}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
