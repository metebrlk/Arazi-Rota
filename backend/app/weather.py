"""Debi ve hava verisi (internet varsa), yoksa elle girilen değerler.

Kaynaklar (ücretsiz, anahtar gerektirmez):
* GloFAS v4 nehir debisi (Copernicus Acil Durum Yönetim Servisi), Open-Meteo Flood API
  üzerinden. ~5 km ızgara, günlük. Yağışın etkisi modelin içinde zaten var: yağış ->
  yüzey akışı -> debi. Büyük akarsular (Asi gibi) için uygun, küçük dereleri çözemez.
* Yağış ve hava sıcaklığı: Open-Meteo hava tahmini (son 92 gün + 3 gün tahmin) ya da
  arşiv API'si (daha eski tarihler).

Küçük dereler için GloFAS yetersiz olduğundan yağıştan debi "rasyonel yöntem" ile
kabaca tahmin edilir: Q = 0.278 · C · i · A  (Q m³/s, i mm/sa, A km², C akış katsayısı).
Bu, mühendislikte küçük havzalar için standart ama kaba bir yöntemdir.

Su sıcaklığı ölçülmediği için son 7 günün hava sıcaklığından kaba tahmin edilir
(akarsular hava sıcaklığını gecikmeli ve sönümlü izler). Elle girilen değer her zaman önceliklidir.
"""
import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
TIMEOUT = 10
USER_AGENT = "arazi-rota (acik kaynak arama-kurtarma prototipi)"


def _get(url: str, params: dict) -> dict:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(full, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as res:  # noqa: S310 (sabit https adresi)
        return json.loads(res.read().decode("utf-8"))


# ------------------------------------------------------------------ ayrıştırıcılar (test edilebilir)
def parse_discharge(data: dict) -> list[dict]:
    d = data.get("daily", {})
    return [{"date": t, "q": (round(float(q), 2) if q is not None else None)}
            for t, q in zip(d.get("time", []), d.get("river_discharge", []))]


def parse_weather(data: dict, at: datetime) -> dict:
    h = data.get("hourly", {})
    times = [datetime.fromisoformat(t) for t in h.get("time", [])]
    pr = h.get("precipitation", [])
    tt = h.get("temperature_2m", [])

    def total(a, b):
        return round(sum(p or 0 for t, p in zip(times, pr) if a <= t < b), 1)

    def mean_temp(a, b):
        v = [x for t, x in zip(times, tt) if a <= t < b and x is not None]
        return round(sum(v) / len(v), 1) if v else None

    air7 = mean_temp(at - timedelta(days=7), at)
    peak6 = max((total(t, t + timedelta(hours=6)) for t in times if at - timedelta(hours=24) <= t <= at),
                default=0.0)
    return {
        "precip_24h_before_mm": total(at - timedelta(hours=24), at),
        "precip_72h_before_mm": total(at - timedelta(hours=72), at),
        "precip_72h_after_mm": total(at, at + timedelta(hours=72)),
        "max_6h_intensity_mm_h": round(peak6 / 6, 2),
        "air_temp_7d_c": air7,
        "water_temp_estimate_c": water_temp_from_air(air7),
    }


def water_temp_from_air(air_c: float | None) -> float | None:
    """Kaba kural: haftalık hava ortalamasının sönümlü hali, 2-28 °C arasına kırpılmış."""
    if air_c is None:
        return None
    return round(min(28.0, max(2.0, 0.8 * air_c + 2.0)), 1)


def rational_discharge(area_km2: float, intensity_mm_h: float, c: float = 0.3,
                       base_l_s_km2: float = 5.0) -> float:
    """Küçük havza için yağış kaynaklı debi + taban akışı (m³/s)."""
    return round(0.278 * c * max(intensity_mm_h, 0.0) * area_km2 + base_l_s_km2 * area_km2 / 1000, 2)


# ------------------------------------------------------------------ çağrılar
def fetch_conditions(lon: float, lat: float, at: datetime, area_km2: float) -> dict:
    """İnternetten debi ve hava verisini toplar. Hata olursa ilgili kısım boş kalır, errors'a yazılır."""
    out: dict = {"errors": [], "sources": []}
    day = at.date()
    try:
        data = _get(FLOOD_URL, {"latitude": lat, "longitude": lon, "daily": "river_discharge",
                                "start_date": (day - timedelta(days=3)).isoformat(),
                                "end_date": (day + timedelta(days=3)).isoformat()})
        series = parse_discharge(data)
        out["discharge_series"] = series
        future = [s for s in series if s["date"] >= day.isoformat() and s["q"] is not None]
        out["glofas_q"] = future[0]["q"] if future else None
        out["sources"].append("GloFAS v4 nehir debisi (Copernicus CEMS) - Open-Meteo Flood API")
    except Exception as exc:  # ağ yok, sunucu hatası vb.
        out["errors"].append(f"Debi verisi alınamadı: {exc}")
    try:
        age = (date.today() - day).days
        common = {"latitude": lat, "longitude": lon, "hourly": "precipitation,temperature_2m",
                  "timezone": "auto"}
        if age <= 85:
            data = _get(FORECAST_URL, common | {"past_days": min(92, age + 8), "forecast_days": 4})
        else:
            data = _get(ARCHIVE_URL, common | {"start_date": (day - timedelta(days=8)).isoformat(),
                                               "end_date": (day + timedelta(days=3)).isoformat()})
        w = parse_weather(data, at.replace(tzinfo=None))
        out["weather"] = w
        out["rational_q"] = rational_discharge(area_km2, w["max_6h_intensity_mm_h"])
        out["sources"].append("Open-Meteo yağış ve sıcaklık")
    except Exception as exc:
        out["errors"].append(f"Hava verisi alınamadı: {exc}")
    return out
