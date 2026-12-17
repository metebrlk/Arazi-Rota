"""Suda sürüklenme modelini kamuya açık gerçek vakalarla karşılaştırır (küçük örneklem, nitel sınama).

Vaka 1 (haber kaynaklı): 2 Şubat 2026'da Defne Turunçlu'da Asi'ye düşen kişinin cansız bedeni
9 gün sonra Asi'nin denize döküldüğü yerde (Samandağ Tekebaşı/Meydan) bulundu.
Model: Antakya bölgesindeki akış yolu + Samandağ bölgesindeki devamı (denize kadar), debi GloFAS
Asi ana kolu günlük serisi, su sıcaklığı hava sıcaklığından (~10 °C).

Vaka 2 (benzer koşul sınaması): Aralık 2026'da Demirköprü'de (bölge dışında) Asi'ye düşen kişinin
bedeni yaklaşık 20 m ileride, 3 m derinlikte bulundu. Nokta bölge dışında olduğu için aynı nehirde,
benzer düşük debide (5 m³/s) Antakya içinden bir noktayla "batmış ceset düştüğü yerin yakınında kalır mı"
sorusu sınanır. Bu bir doğrulama değil, davranış kontrolüdür.

Kullanım (backend klasöründe değil, repo kökünde):
    python scripts/validate_water_cases.py
Çıktı: results/validation/water_cases.md
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.region import load_region  # noqa: E402
from app.water import (DriftParams, concat_paths, downstream_path, hydrology, simulate,  # noqa: E402
                       snap_to_channel)

TURUNCLU_RIVER = (36.148844, 36.188001)      # Nominatim + OSM Asi ekseni (en yakın nokta)
MOUTH = (35.9676, 36.0469)                    # Asi ağzı (OSM Asi çizgisinin son noktası civarı)
# GloFAS v4, Asi ana kolu hücresi (36.225 K, 36.175 D), 2-11 Şubat 2026, m³/s
Q_FEB = [104.20, 138.32, 132.97, 126.35, 129.62, 138.96, 122.03, 131.43, 163.06, 154.60]


def case1(n=2000):
    a_reg = load_region(ROOT / "data" / "antakya")
    s_reg = load_region(ROOT / "data" / "samandag")
    ha, hs = hydrology(a_reg), hydrology(s_reg)
    node, moved = snap_to_channel(a_reg, ha, TURUNCLU_RIVER)
    pa = downstream_path(a_reg, ha, node)
    # Antakya çıkışından Samandağ'da devam: çıkış noktasına en yakın akarsu
    node_s, moved_s = snap_to_channel(s_reg, hs, tuple(pa.lonlat[-1]), max_m=1500)
    ps = downstream_path(s_reg, hs, node_s)
    path = concat_paths(pa, ps)
    L = path.s[-1] / 1000
    rows = []
    for temp in (8.0, 10.0, 12.0):
        sim = simulate(path, DriftParams(Q_FEB, floating=False, water_temp_c=temp, hours=(24, 72, 144, 216),
                                         particles=n))
        for h, (pos, stuck, sub) in sorted(sim["snapshots"].items()):
            rows.append((temp, h, float(np.median(pos)) / 1000, float((pos >= path.s[-1] - 1).mean()),
                         float(stuck.mean())))
    return {"length_km": L, "snap_m": moved, "snap2_m": moved_s,
            "ends": [list(map(float, pa.lonlat[-1])), list(map(float, ps.lonlat[-1]))], "rows": rows}


def case2(n=2000):
    reg = load_region(ROOT / "data" / "antakya")
    hy = hydrology(reg)
    node, _ = snap_to_channel(reg, hy, (36.16, 36.204))
    path = downstream_path(reg, hy, node)
    sim = simulate(path, DriftParams([5.0], floating=False, water_temp_c=12, hours=(1, 6, 24), particles=n))
    out = []
    for h, (pos, stuck, sub) in sorted(sim["snapshots"].items()):
        out.append((h, float((pos <= 100).mean()), float((pos <= 500).mean()), float(np.median(pos))))
    return out


V1_CASE1 = """Vaka 1, ilk sürüm:

| Su sıcaklığı (°C) | Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |
|---|---|---|---|---|
| 8 | 24 | 4.4 | %0 | %93 |
| 8 | 72 | 4.4 | %0 | %100 |
| 8 | 144 | 4.4 | %0 | %100 |
| 8 | 216 | 4.7 | %1 | %98 |
| 10 | 24 | 4.4 | %0 | %93 |
| 10 | 72 | 4.4 | %0 | %100 |
| 10 | 144 | 4.4 | %0 | %100 |
| 10 | 216 | 5.3 | %2 | %96 |
| 12 | 24 | 4.4 | %0 | %93 |
| 12 | 72 | 4.4 | %0 | %100 |
| 12 | 144 | 4.7 | %1 | %98 |
| 12 | 216 | 6.0 | %4 | %95 |"""
V1_CASE2 = """Vaka 2, ilk sürüm:

| Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |
|---|---|---|---|---|
| 8 | 24 | 4.4 | %0 | %93 |
| 8 | 72 | 4.4 | %0 | %100 |
| 8 | 144 | 4.4 | %0 | %100 |
| 8 | 216 | 4.7 | %1 | %98 |
| 10 | 24 | 4.4 | %0 | %93 |
| 10 | 72 | 4.4 | %0 | %100 |
| 10 | 144 | 4.4 | %0 | %100 |
| 10 | 216 | 5.3 | %2 | %96 |
| 12 | 24 | 4.4 | %0 | %93 |
| 12 | 72 | 4.4 | %0 | %100 |
| 12 | 144 | 4.7 | %1 | %98 |
| 12 | 216 | 6.0 | %4 | %95 |

Gerçek: beden 9. günde (216 sa) denize döküldüğü yerde bulundu.

## Vaka 2: düşük debide batmış ceset (Demirköprü benzeri)

Gerçek: beden düştüğü yerden yaklaşık 20 m ileride, 3 m derinlikte bulundu (bölge dışı).
Model, Antakya içindeki Asi noktasında 5 m³/s ile çalıştırıldı.

| Saat | 100 m içinde | 500 m içinde | Medyan (m) |
|---|---|---|---|
| 1 | %1 | %54 | 475 |
| 6 | %1 | %30 | 958 |
| 24 | %1 | %30 | 1025 |"""


def main():
    c1 = case1()
    c2 = case2()
    out = ROOT / "results" / "validation"
    out.mkdir(parents=True, exist_ok=True)
    lines = ["# Suda sürüklenme: kamuya açık vakalarla sınama", "",
             "Küçük örneklem (2 vaka). İstatistiksel doğrulama değildir; modelin davranışının gerçekle",
             "çelişip çelişmediğine bakılır.", "",
             "## Vaka 1: Turunçlu (Defne) -> Asi ağzı (Samandağ), Şubat 2026, 9 gün", "",
             f"Akış yolu uzunluğu (düşme noktası -> deniz): {c1['length_km']:.1f} km. "
             f"Nehre taşıma: {c1['snap_m']:.0f} m; bölge geçişinde {c1['snap2_m']:.0f} m.", "",
             "Debi: GloFAS Asi ana kolu, 104-163 m³/s (taşkına yakın). Kişi batmış kabul edildi.", "",
             "| Su sıcaklığı (°C) | Saat | Medyan mesafe (km) | Denize ulaşmış | Takılı |",
             "|---|---|---|---|---|"]
    for t, h, med, sea, st in c1["rows"]:
        lines.append(f"| {t:.0f} | {h:.0f} | {med:.1f} | %{sea * 100:.0f} | %{st * 100:.0f} |")
    lines += ["", "Gerçek: beden 9. günde (216 sa) denize döküldüğü yerde bulundu.", "",
              "## Vaka 2: düşük debide batmış ceset (Demirköprü benzeri)", "",
              "Gerçek: beden düştüğü yerden yaklaşık 20 m ileride, 3 m derinlikte bulundu (bölge dışı).",
              "Model, Antakya içindeki Asi noktasında 5 m³/s ile çalıştırıldı.", "",
              "| Saat | 100 m içinde | 500 m içinde | Medyan (m) |", "|---|---|---|---|"]
    for h, p100, p500, med in c2:
        lines.append(f"| {h:.0f} | %{p100 * 100:.0f} | %{p500 * 100:.0f} | {med:.0f} |")
    lines += ["", "## İlk sürümün sonucu (düzeltmeden önce)", "",
              "İlk modelde (1) dipteki ceset her akıntıda hareket ediyordu, (2) taşkında takılma en fazla",
              "yarıya iniyordu. Sonuç iki vakada da gerçekle çelişti:", "", V1_CASE1, "", V1_CASE2, "",
              "Yapılan iki fiziksel düzeltme: dipteki ceset için harekete geçme eşiği (0.4-0.9 m/s) ve",
              "debiyle daha güçlü azalan takılma (10/Q)^0.5. Bu iki vaka düzeltmeyi yönlendirdiği için",
              "artık bağımsız doğrulama sayılmaz; yeni vakalarla sınanmalıdır.", "",
              "## Kaynaklar", "",
              "- Vaka 1: Söz Gazetesi, 11.02.2026, https://sozgazetesi.com.tr/2026/02/11/asi-nehrinde-kaybolan-berkandan-aci-haber/",
              "- Vaka 2: Hatay Ekspres, https://www.hatayekspres.com/asi-nehrinde-akintiya-kapilan-vatandasin-cansiz-bedenine-ulasildi/171037",
              "- Konumlar: OpenStreetMap Nominatim; debi: GloFAS v4 (Open-Meteo Flood API); hava: Open-Meteo arşivi."]
    (out / "water_cases.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
