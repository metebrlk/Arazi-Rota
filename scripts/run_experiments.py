"""Bir bölge için bütün araştırma deneylerini sırayla çalıştırır.

1. Tüm patikalar (track dahil) ile değerlendirme
2. Tüm patikalar ile eğitim/test kalibrasyonu
3. Sadece yaya patikaları (path, footway, bridleway, steps) ile kalibrasyon

Kullanım:
    python scripts/run_experiments.py amanos
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOOT = "path,footway,bridleway,steps"


def run(*args: str) -> None:
    print("\n$", " ".join(args), flush=True)
    subprocess.run([sys.executable, *args], cwd=ROOT, check=False)


if __name__ == "__main__":
    region = sys.argv[1] if len(sys.argv) > 1 else "antakya"
    data, out = f"data/{region}", f"results/{region}"
    run("scripts/evaluate_models.py", data, "--samples", "400", "--out", out)
    run("scripts/calibrate.py", data, "--out", out)
    run("scripts/calibrate.py", data, "--out", out, "--highway", FOOT,
        "--min-length", "500", "--name", "calibration_yaya")
