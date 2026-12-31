"""Tests for GPS coordinate validation and NEO-M8N NMEA parser."""

import sys
from pathlib import Path
from tests.conftest import device_headers

# Add firmware folder to verify pure-Python NMEA parsing helpers
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "firmware"))
from gps import parse_nmea_sentence  # noqa: E402


def _with_checksum(body: str) -> str:
    cs = 0
    for ch in body:
        cs ^= ord(ch)
    return f"${body}*{cs:02X}"


def test_gps_zero_and_unavailable_rejected(client):
    r_zero = client.post(
        "/api/device/gps",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "latitude": 0.0, "longitude": 0.0, "gps_fix": True},
    )
    assert r_zero.status_code == 400

    r_nofix = client.post(
        "/api/device/gps",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "latitude": 13.0, "longitude": 80.2, "gps_fix": False},
    )
    assert r_nofix.status_code == 400


def test_gps_valid_fix_stored(client, owner_client):
    r = client.post(
        "/api/device/gps",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "latitude": 13.0067, "longitude": 80.2206, "speed": 28.5, "satellites": 8, "gps_fix": True},
    )
    assert r.status_code == 201
    loc = owner_client.get("/api/vehicles/BIKE-001/location").get_json()["latest_location"]
    assert loc["latitude"] == 13.0067
    assert loc["satellites"] == 8


def test_nmea_parser_accepts_valid_and_rejects_void():
    state = {"gps_fix": False, "latitude": None, "longitude": None, "satellites": 0}
    valid_gga = _with_checksum("GPGGA,123519,1300.4020,N,08013.2360,E,1,08,0.9,10.0,M,0.0,M,,")
    assert parse_nmea_sentence(valid_gga, state) is True
    assert abs(state["latitude"] - 13.0067) < 0.001

    void_rmc = _with_checksum("GPRMC,123519,V,0000.0000,N,00000.0000,E,0.0,0.0,311226,,,N")
    assert parse_nmea_sentence(void_rmc, state) is False
    assert state["gps_fix"] is False
