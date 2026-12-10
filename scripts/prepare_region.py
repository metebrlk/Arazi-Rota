"""Bir pilot bölge için gerçek verileri indirir ve rota motoruna hazırlar.

Ne yapar:
  1. Copernicus DEM GLO-30 (yükseklik) ve ESA WorldCover 2021 (arazi örtüsü)
     dosyalarından sadece bölgeye düşen kısmı internetten okur (COG, tamamını indirmez).
  2. İkisini de bölgenin UTM projeksiyonuna ve aynı 30 m ızgaraya taşır.
  3. (İsteğe bağlı) OpenStreetMap'ten yol ve patikaları Overpass API ile çeker,
     aynı ızgaraya "yol sınıfı" rasteri olarak işler.

Çıktı: data/<bölge>/dem.tif, landcover.tif, paths.tif, osm_ways.geojson, region.json

Kullanım:
    python scripts/prepare_region.py regions/antakya.json
    python scripts/prepare_region.py regions/antakya.json --no-osm
"""
import argparse
import json
import math
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds, transform_geom

ROOT = Path(__file__).resolve().parents[1]

DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM/"
    "Copernicus_DSM_COG_10_{ns}{lat:02d}_00_{ew}{lon:03d}_00_DEM.tif"
)
WORLDCOVER_URL = (
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
    "ESA_WorldCover_10m_2021_v200_{ns}{lat:02d}{ew}{lon:03d}_Map.tif"
)
OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# OSM highway etiketlerini 3 sınıfa ayırıyoruz: 1 = araç yolu, 2 = stabilize/toprak yol, 3 = patika
PATH_CLASSES = {
    1: {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified",
        "residential", "service", "living_street", "pedestrian", "road",
        "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link"},
    2: {"track"},
    3: {"path", "footway", "bridleway", "steps", "cycleway"},
}


def dem_tiles(bbox):
    """bbox'ın kestiği 1x1 derecelik Copernicus paftalarının URL'leri."""
    w, s, e, n = bbox
    for lat in range(math.floor(s), math.ceil(n)):
        for lon in range(math.floor(w), math.ceil(e)):
            yield DEM_URL.format(ns="N" if lat >= 0 else "S", lat=abs(lat),
                                 ew="E" if lon >= 0 else "W", lon=abs(lon))


def worldcover_tiles(bbox):
    """WorldCover 3x3 derecelik paftalar halinde, köşeleri 3'ün katı."""
    w, s, e, n = bbox
    for lat in range(math.floor(s / 3) * 3, math.ceil(n / 3) * 3, 3):
        for lon in range(math.floor(w / 3) * 3, math.ceil(e / 3) * 3, 3):
            yield WORLDCOVER_URL.format(ns="N" if lat >= 0 else "S", lat=abs(lat),
                                        ew="E" if lon >= 0 else "W", lon=abs(lon))


def target_grid(bbox, crs, res):
    """Bölgeyi kapsayan, kenarları res'in katı olan UTM ızgarası."""
    left, bottom, right, top = transform_bounds("EPSG:4326", crs, *bbox, densify_pts=21)
    left, bottom = math.floor(left / res) * res, math.floor(bottom / res) * res
    right, top = math.ceil(right / res) * res, math.ceil(top / res) * res
    width, height = int((right - left) / res), int((top - bottom) / res)
    return from_origin(left, top, res, res), width, height


def warp_into(urls, dst, dst_transform, dst_crs, resampling, src_nodata=None):
    """Uzak COG paftalarını hedef ızgaraya yeniden örnekler (birden fazla pafta üst üste yazılır)."""
    for url in urls:
        print("  okunuyor:", url)
        with rasterio.open("/vsicurl/" + url) as src:
            reproject(
                rasterio.band(src, 1), dst, dst_transform=dst_transform, dst_crs=dst_crs,
                resampling=resampling, src_nodata=src_nodata if src_nodata is not None else src.nodata,
                dst_nodata=dst.dtype.type(0) if dst.dtype.kind in "iu" else np.nan, init_dest_nodata=False,
            )


def fetch_osm(bbox):
    w, s, e, n = bbox
    query = f"""
    [out:json][timeout:120];
    way["highway"]({s},{w},{n},{e});
    out geom tags;
    """
    data = urllib.parse.urlencode({"data": query}).encode()
    req = urllib.request.Request(OVERPASS_URL, data=data, headers={"User-Agent": "arazi-rota/0.1"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        elements = json.load(resp)["elements"]
    features = []
    for el in elements:
        hw = el.get("tags", {}).get("highway")
        cls = next((c for c, tags in PATH_CLASSES.items() if hw in tags), None)
        if cls is None or "geometry" not in el:
            continue
        coords = [[p["lon"], p["lat"]] for p in el["geometry"]]
        features.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"osm_id": el["id"], "highway": hw, "class": cls,
                           "name": el["tags"].get("name")},
        })
    return {"type": "FeatureCollection", "features": features}


def write_tif(path, array, transform, crs, nodata):
    with rasterio.open(path, "w", driver="GTiff", width=array.shape[1], height=array.shape[0],
                       count=1, dtype=array.dtype, crs=crs, transform=transform,
                       nodata=nodata, compress="deflate") as dst:
        dst.write(array, 1)


def prepare(config_path: Path, out_root: Path, with_osm: bool = True) -> Path:
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    bbox, crs, res = cfg["bbox"], CRS.from_user_input(cfg["crs"]), cfg["resolution_m"]
    out = out_root / cfg["id"]
    out.mkdir(parents=True, exist_ok=True)
    transform, width, height = target_grid(bbox, crs, res)
    print(f"Izgara: {width} x {height} piksel, {res} m")
    # UTM dikdörtgeni bbox'tan biraz taşar; paftaları bu genişletilmiş alana göre seç
    grid_bbox = transform_bounds(crs, "EPSG:4326", transform.c, transform.f - height * res,
                                 transform.c + width * res, transform.f, densify_pts=21)

    print("Yükseklik (Copernicus DEM GLO-30)")
    dem = np.full((height, width), np.nan, dtype="float32")
    warp_into(dem_tiles(grid_bbox), dem, transform, crs, Resampling.bilinear)
    write_tif(out / "dem.tif", dem, transform, crs, np.nan)

    print("Arazi örtüsü (ESA WorldCover 2021)")
    lc = np.zeros((height, width), dtype="uint8")
    # Sınıf verisi olduğu için ortalama değil, en sık görülen sınıf (mode) alınır
    warp_into(worldcover_tiles(grid_bbox), lc, transform, crs, Resampling.mode, src_nodata=0)
    write_tif(out / "landcover.tif", lc, transform, crs, 0)

    paths = np.zeros((height, width), dtype="uint8")
    if with_osm:
        print("Yol ve patikalar (OpenStreetMap / Overpass)")
        try:
            ways = fetch_osm(bbox)
            (out / "osm_ways.geojson").write_text(json.dumps(ways), encoding="utf-8")
            # Önce araç yolları, sonra patikalar yazılır; aynı pikselde en düşük sınıf numarası kalsın diye ters sırada.
            for cls in (3, 2, 1):
                shapes = [(transform_geom("EPSG:4326", crs, f["geometry"]), cls)
                          for f in ways["features"] if f["properties"]["class"] == cls]
                if shapes:
                    rasterize(shapes, out=paths, transform=transform, all_touched=True)
            print(f"  {len(ways['features'])} yol/patika işlendi")
        except Exception as exc:  # ağ hatasında bölge yine de kullanılabilir olsun
            print(f"  UYARI: OSM verisi alınamadı ({exc}). Yol/patika olmadan devam ediliyor.",
                  file=sys.stderr)
    write_tif(out / "paths.tif", paths, transform, crs, None)

    meta = {**cfg, "width": width, "height": height,
            "has_osm": bool(paths.any()),
            "elevation_range": [float(np.nanmin(dem)), float(np.nanmax(dem))]}
    (out / "region.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Hazır:", out)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("config", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--no-osm", action="store_true", help="OpenStreetMap verisini indirme")
    a = p.parse_args()
    prepare(a.config, a.out, with_osm=not a.no_osm)
