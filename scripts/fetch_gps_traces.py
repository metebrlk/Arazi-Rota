"""OpenStreetMap'e yüklenmiş herkese açık GPS izlerini bir bölge için indirir.

OSM API'nin /trackpoints uç noktası, kutu içindeki GPS noktalarını sayfa sayfa (5000 nokta)
GPX olarak verir. Sadece "identifiable" ve "trackable" izler sıralı ve zaman damgalıdır; hız
analizi için bunlar kullanılır. Ayrıntı: https://wiki.openstreetmap.org/wiki/API_v0.6#GPS_traces

Veriler ODbL lisanslıdır. Ham izler Git'e eklenmez (data/<bölge>/gps/ .gitignore'da),
sadece toplu sonuçlar paylaşılır.

Kullanım:
    python scripts/fetch_gps_traces.py regions/antakya.json --max-pages 300
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.openstreetmap.org/api/0.6/trackpoints?bbox={w},{s},{e},{n}&page={page}"


def fetch(cfg_path: Path, out_root: Path, max_pages: int, pause: float) -> None:
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    w, s, e, n = cfg["bbox"]
    if (e - w) * (n - s) > 0.25:
        raise SystemExit("OSM API en fazla 0.25 derece kare kabul ediyor; bbox'ı küçültün.")
    out = out_root / cfg["id"] / "gps"
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for page in range(max_pages):
        target = out / f"page_{page:04d}.gpx"
        if target.exists() and target.stat().st_size > 0:
            body = target.read_bytes()
        else:
            url = API.format(w=w, s=s, e=e, n=n, page=page)
            req = urllib.request.Request(url, headers={"User-Agent": "arazi-rota/0.1 (research)"})
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        body = resp.read()
                    break
                except urllib.error.URLError as exc:
                    print(f"  sayfa {page}: {exc}, tekrar deneniyor")
                    time.sleep(5 * (attempt + 1))
            else:
                raise SystemExit(f"sayfa {page} indirilemedi")
            time.sleep(pause)
        count = body.count(b"<trkpt")
        if count == 0:
            target.unlink(missing_ok=True)
            break
        target.write_bytes(body)
        total += count
        print(f"sayfa {page}: {count} nokta (toplam {total})", flush=True)
    print(f"Bitti: {total} nokta, {out}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("config", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--max-pages", type=int, default=300)
    p.add_argument("--pause", type=float, default=1.0, help="istekler arası bekleme (sn), API'ye nazik olmak için")
    a = p.parse_args()
    fetch(a.config, a.out, a.max_pages, a.pause)
