"""Tests for biometric fingerprint ID auth, fail-closed checks, and owner auth."""

from tests.conftest import device_headers


def test_registered_driver_authentication_succeeds(client):
    resp = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 1, "create_trip": True},
    )
    data = resp.get_json()
    assert resp.status_code == 200
    assert data["authorised"] is True
    assert data["vehicle_lock_status"] == "UNLOCKED"
    assert data["session_id"].startswith("TRIP-")


def test_unknown_driver_rejected(client):
    resp = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 99},
    )
    data = resp.get_json()
    assert resp.status_code == 403
    assert data["authorised"] is False
    assert data["code"] == "DRIVER_NOT_REGISTERED"
    assert data["vehicle_lock_status"] == "LOCKED"


def test_expired_licence_blocks_unlock(client):
    resp = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 2},
    )
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "LICENCE_EXPIRED"


def test_category_mismatch_blocks_unlock(client):
    resp = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 3},
    )
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "CATEGORY_MISMATCH"


def test_unassigned_driver_rejected_on_wrong_vehicle(client):
    # Slot #4 belongs to BIKE-002 only
    resp = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 4},
    )
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "DRIVER_NOT_PERMITTED"


def test_unauthenticated_device_rejected(client):
    resp = client.post(
        "/api/device/authentication",
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 1},
    )
    assert resp.status_code == 401
