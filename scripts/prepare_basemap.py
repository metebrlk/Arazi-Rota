"""Çevrimdışı altlık harita hazırlar: bölgenin vektör karolarını tek bir PMTiles dosyasına çıkarır.

Ne yapar:
  1. Protomaps'in go-pmtiles komut satırı aracını (işletim sistemine uygun sürüm) indirir.
  2. Protomaps'in günlük dünya derlemesinden (build.protomaps.com, OpenStreetMap verisi)
     sadece bölgenin kutusunu çıkarır -> data/basemap/<bölge>.pmtiles (birkaç-birkaç on MB).
     Tüm dünyayı indirmez: HTTP aralık istekleriyle sadece gereken karoları okur.
  3. Harita yazı tiplerini (glyph) ve sembollerini (sprite) indirir -> data/basemap/fonts, sprites.

Bundan sonra uygulama internet olmadan da sokak, yol, yerleşim adı gösterebilir.

Kullanım:
    python scripts/prepare_basemap.py regions/antakya.json regions/amanos.json
"""
import argparse
import datetime as dt
import io
import json
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UA = {"User-Agent": "arazi-rota/0.1"}
ASSETS_ZIP = "https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.zip"
FONTS = ["Noto Sans Regular", "Noto Sans Medium", "Noto Sans Italic"]


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


def pmtiles_cli(tools: Path) -> Path:
    exe = tools / ("pmtiles.exe" if platform.system() == "Windows" else "pmtiles")
    if exe.exists():
        return exe
    rel = json.loads(get("https://api.github.com/repos/protomaps/go-pmtiles/releases/latest"))
    system = {"Windows": "Windows", "Linux": "Linux", "Darwin": "Darwin"}[platform.system()]
    machine = platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "x86_64"
    asset = next(a for a in rel["assets"] if system in a["name"] and arch in a["name"])
    print("indiriliyor:", asset["name"])
    data = get(asset["browser_download_url"])
    tools.mkdir(parents=True, exist_ok=True)
    if asset["name"].endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            name = next(n for n in z.namelist() if Path(n).name.startswith("pmtiles"))
            exe.write_bytes(z.read(name))
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            member = next(m for m in t.getmembers() if Path(m.name).name == "pmtiles")
            exe.write_bytes(t.extractfile(member).read())
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


def latest_build() -> str:
    today = dt.date.today()
    for back in range(0, 21):
        day = (today - dt.timedelta(days=back)).strftime("%Y%m%d")
        url = f"https://build.protomaps.com/{day}.pmtiles"
        try:
            req = urllib.request.Request(url, method="HEAD", headers=UA)
            with urllib.request.urlopen(req, timeout=30):
                return url
        except Exception:
            continue
    raise SystemExit("Son 3 haftada Protomaps derlemesi bulunamadı.")


def assets(out: Path) -> None:
    if (out / "fonts" / FONTS[0]).exists() and (out / "sprites").exists():
        return
    print("yazı tipleri ve semboller indiriliyor")
    with zipfile.ZipFile(io.BytesIO(get(ASSETS_ZIP))) as z:
        for n in z.namelist():
            parts = Path(n).parts
            if len(parts) < 3 or n.endswith("/"):
                continue
            kind = parts[1]
            if kind == "fonts" and parts[2] in FONTS or kind == "sprites" and parts[2] == "v4":
                target = out.joinpath(*parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(n))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("configs", nargs="+", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "data" / "basemap")
    p.add_argument("--maxzoom", type=int, default=15)
    p.add_argument("--margin", type=float, default=0.03, help="kutuya eklenecek pay (derece)")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    exe = pmtiles_cli(ROOT / ".tools")
    src = latest_build()
    print("kaynak:", src)
    for cfg_path in a.configs:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        w, s, e, n = cfg["bbox"]
        m = a.margin
        target = a.out / f"{cfg['id']}.pmtiles"
        print(f"{cfg['id']}: çıkarılıyor -> {target}")
        subprocess.run([str(exe), "extract", src, str(target), f"--bbox={w - m},{s - m},{e + m},{n + m}",
                        f"--maxzoom={a.maxzoom}"], check=True)
        print(f"  {target.stat().st_size / 1e6:.1f} MB")
    assets(a.out)
    print("Hazır. Sunucuyu yeniden başlatın; altlık otomatik olarak çevrimdışı olana geçer.")


if __name__ == "__main__":
    sys.exit(main())
