"""Koordinat dönüşümleri: enlem/boylam <-> MGRS."""
import mgrs

_converter = mgrs.MGRS()


def to_mgrs(lat: float, lon: float, precision: int = 5) -> str:
    """Enlem/boylamı MGRS metnine çevirir. precision=5 -> 1 metre hassasiyet."""
    return _converter.toMGRS(lat, lon, MGRSPrecision=precision)


def from_mgrs(code: str) -> tuple[float, float]:
    """MGRS metnini (enlem, boylam) çiftine çevirir."""
    lat, lon = _converter.toLatLon(code.replace(" ", "").upper())
    return lat, lon
