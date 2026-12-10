import pytest

from app.coords import describe, format_mgrs, from_mgrs, parse, to_mgrs

ANKARA = (39.9208, 32.8541)


def test_mgrs_round_trip():
    code = to_mgrs(*ANKARA)
    assert code.startswith("36S")
    lat, lon = from_mgrs(code)
    assert lat == pytest.approx(ANKARA[0], abs=1e-4) and lon == pytest.approx(ANKARA[1], abs=1e-4)


def test_format_mgrs():
    assert format_mgrs("37SBA4465309871") == "37S BA 44653 09871"


@pytest.mark.parametrize("text", [
    "36.2025, 36.160556",
    "36.2025 36.160556",
    "36,2025, 36,160556",
    "36°12'09\"N 36°09'38\"E",
    "36 12 9 N 36 9 38 E",
    "36°12'09\"K 36°09'38\"D",       # Türkçe yön harfleri
    "37S BA 44711 10147",
    "37SBA4471110147",
])
def test_parse_formats(text):
    lat, lon = parse(text)
    assert lat == pytest.approx(36.2025, abs=2e-4)
    assert lon == pytest.approx(36.1606, abs=2e-4)


def test_parse_southern_western():
    lat, lon = parse("33°52'00\"S 151°12'00\"W")
    assert lat < 0 and lon < 0


@pytest.mark.parametrize("bad", ["", "merhaba", "95, 200"])
def test_parse_rejects(bad):
    with pytest.raises(ValueError):
        parse(bad)


def test_describe_has_all_formats():
    d = describe(*ANKARA)
    assert set(d) == {"lat", "lon", "dms", "mgrs"}
    assert "N" in d["dms"] and "E" in d["dms"]
