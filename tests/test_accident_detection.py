"""Tests for suspected impact ingestion, duplicate suppression, and confirmation."""

from tests.conftest import device_headers


def test_suspected_impact_event_and_duplicate_cooldown(client):
    payload = {
        "vehicle_id": "BIKE-001",
        "accel_x": 3.1,
        "accel_y": -1.5,
        "accel_z": 2.0,
        "gyro_x": 150.0,
        "gyro_y": -180.0,
        "gyro_z": 50.0,
        "latitude": 13.0067,
        "longitude": 80.2206,
        "confirmed": True,
        "dedup_key": "evt-key-1",
    }
    r1 = client.post("/api/device/accident-event", headers=device_headers(), json=payload)
    assert r1.status_code == 201
    assert r1.get_json()["duplicate"] is False
    assert r1.get_json()["event"]["event_status"] == "NOTIFICATION_SENT"

    # Exact same dedup key is ignored
    r_dup = client.post("/api/device/accident-event", headers=device_headers(), json=payload)
    assert r_dup.status_code == 200
    assert r_dup.get_json()["duplicate"] is True

    # Different key inside cooldown window is also suppressed
    payload2 = {**payload, "dedup_key": "evt-key-2"}
    r_cd = client.post("/api/device/accident-event", headers=device_headers(), json=payload2)
    assert r_cd.status_code == 200
    assert r_cd.get_json()["duplicate"] is True
