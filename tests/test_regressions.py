"""Regression tests for defects found during the project audit."""

from backend.extensions import db
from backend.models import AccidentEvent, FingerprintMapping, Notification, Trip, Vehicle
from tests.conftest import TOKEN_B2, device_headers


def _auth(client, fp=1):
    return client.post("/api/device/authentication", headers=device_headers(),
                       json={"vehicle_id": "BIKE-001", "fingerprint_id": fp}).get_json()


def _impact(client, **extra):
    body = {"vehicle_id": "BIKE-001", "confirmed": True, "accel_x": 4.0, **extra}
    return client.post("/api/device/accident-event", headers=device_headers(), json=body)


def test_stale_trip_end_does_not_end_newer_trip(app, client):
    old = _auth(client)["session_id"]
    new = _auth(client)["session_id"]
    client.post("/api/device/trip/end", headers=device_headers(), json={"session_id": old})
    with app.app_context():
        assert db.session.get(Trip, new).trip_status == "ACTIVE"
        assert db.session.get(Vehicle, "BIKE-001").lock_status == "UNLOCKED"


def test_other_vehicle_session_is_not_linked(app, client):
    other = client.post("/api/device/authentication", headers=device_headers("PICO-BIKE-002", TOKEN_B2),
                        json={"fingerprint_id": 4}).get_json()["session_id"]
    event = _impact(client, session_id=other).get_json()["event"]
    assert event["session_id"] != other and event["driver_id"] != "DRV-004"
    gps = client.post("/api/device/gps", headers=device_headers(),
                      json={"session_id": other, "latitude": 9.4, "longitude": 77.5}).get_json()
    assert gps["location"]["session_id"] is None


def test_buffered_events_keep_their_own_time(app, client):
    _impact(client, dedup_key="a", age_seconds=600)
    second = _impact(client, dedup_key="b")
    assert second.status_code == 201 and second.get_json()["duplicate"] is False


def test_cancelled_event_cannot_be_confirmed(app, owner_client):
    eid = _impact(owner_client, confirmed=False).get_json()["event"]["event_id"]
    owner_client.post(f"/api/events/{eid}/cancel")
    owner_client.post(f"/api/events/{eid}/confirm")
    with app.app_context():
        assert db.session.get(AccidentEvent, eid).confirmation_status == "CANCELLED"
        assert Notification.query.count() == 0


def test_manual_slot_held_by_failed_mapping(app, owner_client):
    with app.app_context():
        db.session.get(FingerprintMapping, "M2").enrolment_status = "FAILED"
        db.session.commit()
    r = owner_client.post("/api/drivers/DRV-001/enrol-fingerprint",
                          json={"vehicle_id": "BIKE-001", "mode": "MANUAL_LOCAL", "fingerprint_id": 2})
    assert r.status_code == 200


def test_reenrolment_reuses_slot_and_needs_sensor_proof(app, owner_client):
    r = owner_client.post("/api/drivers/DRV-001/enrol-fingerprint",
                          json={"vehicle_id": "BIKE-001"}).get_json()
    assert r["mapping"]["fingerprint_id"] == 1
    owner_client.post("/api/device/command-ack", headers=device_headers(),
                      json={"command_id": r["command"]["command_id"], "status": "COMPLETED"})
    with app.app_context():
        assert db.session.get(FingerprintMapping, "M1").enrolment_status != "ENROLLED"


def test_vehicle_device_conflict_leaves_no_orphan(app, owner_client):
    r = owner_client.post("/api/vehicles", json={"vehicle_id": "BIKE-009", "vehicle_name": "X",
                                                 "device_id": "PICO-BIKE-001"})
    assert r.status_code == 409
    with app.app_context():
        assert db.session.get(Vehicle, "BIKE-009") is None


def test_hard_delete_with_history_is_refused(app, owner_client):
    _auth(owner_client)
    assert owner_client.delete("/api/vehicles/BIKE-001?hard=1").status_code == 409


def test_settings_are_validated(owner_client):
    r = owner_client.put("/api/settings", json={"accident_cooldown_seconds": "abc"})
    assert r.status_code == 400


def test_bad_location_limit(owner_client):
    assert owner_client.get("/api/vehicles/BIKE-001/location?limit=abc").status_code == 200


def test_env_phone_used_when_setting_is_placeholder(app, client):
    app.config["OWNER_PHONE_NUMBER"] = "+919000000001"
    _impact(client)
    with app.app_context():
        assert Notification.query.one().recipient == "+919000000001"


def test_heartbeat_sends_detection_config(client):
    r = client.post("/api/device/heartbeat", headers=device_headers(), json={}).get_json()
    assert r["config"]["impact_accel_threshold_g"] == 3.0
