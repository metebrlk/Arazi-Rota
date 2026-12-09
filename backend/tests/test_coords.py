from app.coords import from_mgrs, to_mgrs


def test_mgrs_round_trip():
    lat, lon = 39.9208, 32.8541  # Ankara, Kızılay
    code = to_mgrs(lat, lon)
    assert code.startswith("36S")
    back_lat, back_lon = from_mgrs(code)
    assert abs(back_lat - lat) < 1e-4 and abs(back_lon - lon) < 1e-4
