"""Tests for multi-vehicle management, heartbeat offline detection, and isolation."""

from datetime import timedelta
from backend.extensions import db
from backend.models import Device
from backend.utils.validators import utc_now
from tests.conftest import TOKEN_B2, device_headers


def test_multi_vehicle_create_and_duplicate_prevented(owner_client):
    r1 = owner_client.post(
        "/api/vehicles",
        json={"vehicle_id": "BIKE-003", "vehicle_name": "Office Bike", "device_id": "PICO-BIKE-003"},
    )
    assert r1.status_code == 201
    assert "device_token_once" in r1.get_json()

    r_dup = owner_client.post(
        "/api/vehicles",
        json={"vehicle_id": "BIKE-003", "vehicle_name": "Duplicate Bike"},
    )
    assert r_dup.status_code == 409


def test_device_offline_detection_by_heartbeat_timeout(app, owner_client, client):
    # Fresh heartbeat -> ONLINE
    hb = client.post("/api/device/heartbeat", headers=device_headers(), json={"rssi_dbm": -55})
    assert hb.status_code == 200
    v_res = owner_client.get("/api/vehicles/BIKE-001")
    assert v_res.get_json()["vehicle"]["connection_status"] == "ONLINE"

    # Stale heartbeat -> OFFLINE
    with app.app_context():
        dev = db.session.get(Device, "PICO-BIKE-001")
        dev.last_seen = utc_now() - timedelta(minutes=5)
        db.session.commit()

    v_res2 = owner_client.get("/api/vehicles/BIKE-001")
    assert v_res2.get_json()["vehicle"]["connection_status"] == "OFFLINE"


def test_cross_vehicle_spoofing_blocked(client):
    # PICO-BIKE-001 token attempting to post data for BIKE-002
    resp = client.post(
        "/api/device/gps",
        headers=device_headers("PICO-BIKE-001"),
        json={"vehicle_id": "BIKE-002", "latitude": 13.0, "longitude": 80.2, "gps_fix": True},
    )
    assert resp.status_code == 403

    # PICO-BIKE-002 token succeeds for BIKE-002
    ok = client.post(
        "/api/device/gps",
        headers=device_headers("PICO-BIKE-002", TOKEN_B2),
        json={"vehicle_id": "BIKE-002", "latitude": 13.04, "longitude": 80.26, "gps_fix": True},
    )
    assert ok.status_code == 201
