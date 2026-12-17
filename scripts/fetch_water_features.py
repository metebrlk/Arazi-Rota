"""Bir bölge için OSM'den su yapılarını indirir: akarsu eksenleri, baraj, savak, şelale ve köprüler.

Su sürüklenme modülü (backend/app/water.py) bu dosya varsa:
  * akarsu eksenlerini DEM'e "yakar" (akış ağı gerçek yatağı izler),
  * köprüleri DEM sezgisi yerine OSM'den alır,
  * baraj ve savakları takılma / durma noktası olarak kullanır.

Çıktı: data/<bölge>/osm_water.geojson   (© OpenStreetMap katkıcıları, ODbL)

Kullanım (Overpass bazen 502/504 verir, tekrar deneyin):
    python scripts/fetch_water_features.py regions/antakya.json
"""
import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def query(bbox) -> str:
    w, s, e, n = bbox
    b = f"({s},{w},{n},{e})"
    return f"""
    [out:json][timeout:180];
    (
      way["waterway"~"^(river|stream|canal|drain|dam|weir)$"]{b};
      node["waterway"~"^(dam|weir|waterfall|lock_gate)$"]{b};
      way["bridge"]["highway"]{b};
      way["bridge"]["railway"]{b};
    );
    out geom tags;
    """


def kind_of(tags: dict) -> str | None:
    ww = tags.get("waterway")
    if ww in ("dam", "weir", "waterfall", "lock_gate"):
        return ww
    if ww in ("river", "stream", "canal", "drain"):
        return "river" if ww in ("river", "canal") else "stream"
    if tags.get("bridge") and tags.get("bridge") != "no":
        return "bridge"
    return None


def to_features(elements: list) -> list:
    out = []
    for el in elements:
        tags = el.get("tags", {})
        kind = kind_of(tags)
        if kind is None:
            continue
        if el["type"] == "node":
            geom = {"type": "Point", "coordinates": [el["lon"], el["lat"]]}
        elif "geometry" in el:
            geom = {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in el["geometry"]]}
        else:
            continue
        out.append({"type": "Feature", "geometry": geom,
                    "properties": {"osm_id": el["id"], "kind": kind, "name": tags.get("name"),
                                   "waterway": tags.get("waterway"), "highway": tags.get("highway")}})
    return out


def fetch(cfg_path: Path, out_root: Path) -> Path:
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    data = urllib.parse.urlencode({"data": query(cfg["bbox"])}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(OVERPASS_URL, data=data, headers={"User-Agent": "arazi-rota/0.2"})
            with urllib.request.urlopen(req, timeout=240) as resp:
                elements = json.load(resp)["elements"]
            break
        except Exception as exc:  # 429/502/504
            if attempt == 3:
                raise
            print(f"Overpass hatası ({exc}), {10 * (attempt + 1)} sn sonra tekrar")
            time.sleep(10 * (attempt + 1))
    feats = to_features(elements)
    out = out_root / cfg["id"] / "osm_water.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False),
                   encoding="utf-8")
    counts = {}
    for f in feats:
        counts[f["properties"]["kind"]] = counts.get(f["properties"]["kind"], 0) + 1
    print(f"{out}: {counts}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("region", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    fetch(a.region, a.out)
