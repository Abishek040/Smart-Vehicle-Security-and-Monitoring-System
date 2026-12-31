"""Tests for trip creation, active tracking, and completion."""

from tests.conftest import device_headers


def test_trip_creation_and_completion_flow(client, owner_client):
    auth = client.post(
        "/api/device/authentication",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "fingerprint_id": 1, "create_trip": True},
    )
    assert auth.status_code == 200
    session_id = auth.get_json()["session_id"]

    trips = owner_client.get("/api/trips?vehicle_id=BIKE-001&status=ACTIVE").get_json()["trips"]
    assert len(trips) == 1
    assert trips[0]["session_id"] == session_id

    end = client.post(
        "/api/device/trip/end",
        headers=device_headers(),
        json={"vehicle_id": "BIKE-001", "session_id": session_id},
    )
    assert end.status_code == 200
    assert end.get_json()["vehicle_lock_status"] == "LOCKED"
    assert end.get_json()["trip"]["trip_status"] == "COMPLETED"
