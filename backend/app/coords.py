"""Koordinat dönüşümleri ve serbest metin koordinat ayrıştırma.

Desteklenen girişler:
  * Ondalık derece:  "36.2025, 36.1606"  (önce enlem, sonra boylam)
  * DMS:             "36°12'09\"N 36°09'38\"E"  ya da  "36 12 9 N 36 9 38 E"
  * MGRS:            "37S BA 12345 67890"  (boşluklu ya da boşluksuz)
"""
import re

import mgrs

_converter = mgrs.MGRS()


def to_mgrs(lat: float, lon: float, precision: int = 5) -> str:
    """Enlem/boylamı MGRS metnine çevirir. precision=5 -> 1 metre hassasiyet."""
    return _converter.toMGRS(lat, lon, MGRSPrecision=precision)


def format_mgrs(code: str) -> str:
    """'37SBA1234567890' -> '37S BA 12345 67890' (okunaklı biçim)."""
    m = re.match(r"^(\d{1,2}[C-X])([A-Z]{2})(\d*)$", code)
    if not m:
        return code
    zone, square, digits = m.groups()
    half = len(digits) // 2
    return f"{zone} {square} {digits[:half]} {digits[half:]}".strip()


def from_mgrs(code: str) -> tuple[float, float]:
    lat, lon = _converter.toLatLon(code.replace(" ", "").upper())
    return lat, lon


def to_dms(value: float, positive: str, negative: str) -> str:
    hemi = positive if value >= 0 else negative
    value = abs(value)
    d = int(value)
    m = int((value - d) * 60)
    s = (value - d - m / 60) * 3600
    return f"{d}°{m:02d}'{s:04.1f}\"{hemi}"


_DMS = re.compile(
    r"(\d{1,3})[°\s]+(\d{1,2})['′\s]+(\d{1,2}(?:[.,]\d+)?)[\"″\s]*([NSKG])\W*"
    r"(\d{1,3})[°\s]+(\d{1,2})['′\s]+(\d{1,2}(?:[.,]\d+)?)[\"″\s]*([EWDB])",
    re.IGNORECASE,
)
_DD = re.compile(r"^\s*(-?\d{1,2}(?:[.,]\d+)?)\s*[,;\s]\s*(-?\d{1,3}(?:[.,]\d+)?)\s*$")


def parse(text: str) -> tuple[float, float]:
    """Serbest metni (enlem, boylam) çiftine çevirir. Tanınmazsa ValueError fırlatır."""
    t = text.strip()
    if m := _DD.match(t.replace(", ", " ") if t.count(",") > 1 else t):
        lat, lon = (float(g.replace(",", ".")) for g in m.groups())
    elif m := _DMS.search(t):
        g = m.groups()
        lat = int(g[0]) + int(g[1]) / 60 + float(g[2].replace(",", ".")) / 3600
        lon = int(g[4]) + int(g[5]) / 60 + float(g[6].replace(",", ".")) / 3600
        # Türkçe kısaltmalar da kabul: K(uzey)/G(üney), D(oğu)/B(atı)
        if g[3].upper() in "SG":
            lat = -lat
        if g[7].upper() in "WB":
            lon = -lon
    else:
        try:
            return from_mgrs(t)
        except Exception as exc:
            raise ValueError(f"koordinat tanınmadı: {text!r}") from exc
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("koordinat aralık dışında")
    return lat, lon


def describe(lat: float, lon: float) -> dict:
    return {
        "lat": round(lat, 6),
        "lon": round(lon, 6),
        "dms": f"{to_dms(lat, 'N', 'S')} {to_dms(lon, 'E', 'W')}",
        "mgrs": format_mgrs(to_mgrs(lat, lon)),
    }
