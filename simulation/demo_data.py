"""Demo data seeder for showcasing multi-vehicle management, trips, GPS, and alerts.

Clearly marks vehicles with is_demo=True. Safe to run repeatedly (idempotent).
"""

from __future__ import annotations
import uuid
from datetime import date, timedelta

from backend.extensions import db
from backend.models import (
    AccidentEvent,
    AuthenticationAttempt,
    Device,
    Driver,
    DriverVehicleAssignment,
    FingerprintMapping,
    GpsLocation,
    Notification,
    SensorTelemetry,
    Trip,
    Vehicle,
)
from backend.utils.security import hash_device_token
from backend.utils.validators import utc_now

DEMO_DEVICE_TOKENS = {
    "PICO-BIKE-001": "svs_demo_token_bike_001_change_me",
    "PICO-BIKE-002": "svs_demo_token_bike_002_change_me",
    "PICO-BIKE-003": "svs_demo_token_bike_003_change_me",
}


def seed_demo_data(app) -> dict:
    """Populate realistic multi-vehicle demonstration data for local evaluation."""
    with app.app_context():
        now = utc_now()

        vehicles_spec = [
            (
                "BIKE-001",
                "My Bike",
                "TN-09-AB-1001",
                "MOTORCYCLE",
                "Primary educational tabletop prototype (Pico 2 W + R307 + NEO-M8N + MPU6500 + 16x2 LCD).",
                "UNLOCKED",
                "ACTIVE",
                "PICO-BIKE-001",
                now - timedelta(seconds=5),  # ONLINE
            ),
            (
                "BIKE-002",
                "Family Bike",
                "TN-09-CD-2002",
                "MOTORCYCLE",
                "Secondary vehicle record demonstrating multi-vehicle management (currently offline).",
                "LOCKED",
                "INACTIVE",
                "PICO-BIKE-002",
                now - timedelta(minutes=18),  # OFFLINE
            ),
            (
                "BIKE-003",
                "Office Bike",
                "TN-09-EF-3003",
                "MOTORCYCLE",
                "Tertiary commuter bike record demonstrating online locked standby.",
                "LOCKED",
                "INACTIVE",
                "PICO-BIKE-003",
                now - timedelta(seconds=8),  # ONLINE
            ),
        ]

        for vid, name, reg, vtype, desc, lock_st, trip_st, dev_id, last_seen in vehicles_spec:
            vehicle = db.session.get(Vehicle, vid)
            if not vehicle:
                vehicle = Vehicle(
                    vehicle_id=vid,
                    vehicle_name=name,
                    registration_number=reg,
                    vehicle_type=vtype,
                    description=desc,
                    active_status="ACTIVE",
                    lock_status=lock_st,
                    trip_status=trip_st,
                    is_demo=True,
                )
                db.session.add(vehicle)
                db.session.flush()

            if not db.session.get(Device, dev_id):
                token = DEMO_DEVICE_TOKENS[dev_id]
                db.session.add(
                    Device(
                        device_id=dev_id,
                        vehicle_id=vid,
                        api_token_hash=hash_device_token(token),
                        token_hint=token[-6:],
                        device_status="ONLINE" if (now - last_seen).total_seconds() <= 45 else "OFFLINE",
                        is_active=True,
                        firmware_version="1.0.0-pico2w",
                        last_seen=last_seen,
                        ip_address="192.168.1.42" if vid == "BIKE-001" else "192.168.1.55",
                        rssi_dbm=-58 if vid == "BIKE-001" else -67,
                    )
                )

        db.session.commit()

        drivers_spec = [
            (
                "DRV-001",
                "Arun Kumar",
                "+919876543210",
                "arun.demo@example.local",
                "TN0920230011223",
                "MCWG",
                date.today() + timedelta(days=540),
                "ACTIVE",
                ["BIKE-001", "BIKE-003"],
                [("BIKE-001", 1, "ENROLLED", "SIMULATION"), ("BIKE-003", 1, "ENROLLED", "SIMULATION")],
            ),
            (
                "DRV-002",
                "Priya Nair",
                "+919876543211",
                "priya.demo@example.local",
                "TN0920220044556",
                "MCWG",
                date.today() + timedelta(days=260),
                "ACTIVE",
                ["BIKE-001", "BIKE-002"],
                [("BIKE-001", 2, "ENROLLED", "SIMULATION"), ("BIKE-002", 2, "PENDING", "REMOTE")],
            ),
            (
                "DRV-003",
                "Karthik Raj",
                "+919876543212",
                "karthik.demo@example.local",
                "TN0920180077889",
                "MCWG",
                date.today() - timedelta(days=45),  # EXPIRED demo record
                "ACTIVE",
                ["BIKE-001"],
                [("BIKE-001", 3, "ENROLLED", "SIMULATION")],
            ),
            (
                "DRV-004",
                "Meena Suresh",
                "+919876543213",
                "meena.demo@example.local",
                "TN0920240099001",
                "LMV",  # Car-only category mismatch demo
                date.today() + timedelta(days=700),
                "ACTIVE",
                ["BIKE-002"],
                [("BIKE-002", 4, "ENROLLED", "SIMULATION")],
            ),
        ]

        for did, name, phone, email, lic_no, lic_cat, exp, lic_st, vids, fp_list in drivers_spec:
            driver = db.session.get(Driver, did)
            if not driver:
                driver = Driver(
                    driver_id=did,
                    full_name=name,
                    phone=phone,
                    email=email,
                    licence_number=lic_no,
                    licence_category=lic_cat,
                    licence_expiry_date=exp,
                    licence_status=lic_st,
                    last_licence_validation_at=now - timedelta(minutes=12),
                    is_active=True,
                )
                db.session.add(driver)
                db.session.flush()

            for vid in vids:
                if not DriverVehicleAssignment.query.filter_by(driver_id=did, vehicle_id=vid).first():
                    db.session.add(
                        DriverVehicleAssignment(driver_id=did, vehicle_id=vid, is_active=True)
                    )
            for vid, slot_id, status, mode in fp_list:
                if not FingerprintMapping.query.filter_by(driver_id=did, vehicle_id=vid).first():
                    db.session.add(
                        FingerprintMapping(
                            mapping_id=f"FPM-{uuid.uuid4().hex[:10].upper()}",
                            driver_id=did,
                            vehicle_id=vid,
                            fingerprint_id=slot_id,
                            enrolment_status=status,
                            enrolment_mode=mode,
                        )
                    )

        db.session.commit()

        # Trips & GPS history
        if not db.session.get(Trip, "TRIP-DEMO-001"):
            active_trip = Trip(
                session_id="TRIP-DEMO-001",
                vehicle_id="BIKE-001",
                driver_id="DRV-001",
                start_time=now - timedelta(minutes=22),
                auth_result="AUTHORISED",
                trip_status="ACTIVE",
                start_lat=13.0067,
                start_lon=80.2206,
                last_lat=13.0012,
                last_lon=80.2442,
            )
            past_trip = Trip(
                session_id="TRIP-DEMO-002",
                vehicle_id="BIKE-002",
                driver_id="DRV-002",
                start_time=now - timedelta(hours=5),
                end_time=now - timedelta(hours=4, minutes=18),
                auth_result="AUTHORISED",
                trip_status="COMPLETED",
                start_lat=13.0382,
                start_lon=80.2565,
                last_lat=13.0475,
                last_lon=80.2681,
            )
            office_trip = Trip(
                session_id="TRIP-DEMO-003",
                vehicle_id="BIKE-003",
                driver_id="DRV-001",
                start_time=now - timedelta(hours=2),
                end_time=now - timedelta(hours=1, minutes=30),
                auth_result="AUTHORISED",
                trip_status="COMPLETED",
                start_lat=12.9815,
                start_lon=80.2180,
                last_lat=12.9901,
                last_lon=80.2255,
            )
            db.session.add_all([active_trip, past_trip, office_trip])
            db.session.commit()

            # GPS trail for BIKE-001
            bike1_pts = [
                (13.0067, 80.2206, 21.4, 8, 20),
                (13.0082, 80.2268, 28.6, 9, 15),
                (13.0063, 80.2371, 33.2, 9, 10),
                (13.0012, 80.2442, 26.8, 10, 4),
            ]
            for idx, (lat, lon, spd, sats, mins_ago) in enumerate(bike1_pts, start=1):
                db.session.add(
                    GpsLocation(
                        location_id=f"LOC-DEMO-B1-{idx}",
                        vehicle_id="BIKE-001",
                        session_id="TRIP-DEMO-001",
                        latitude=lat,
                        longitude=lon,
                        speed=spd,
                        gps_fix=True,
                        satellites=sats,
                        gps_timestamp=now - timedelta(minutes=mins_ago),
                        recorded_at=now - timedelta(minutes=mins_ago),
                    )
                )

            db.session.add(
                GpsLocation(
                    location_id="LOC-DEMO-B2-1",
                    vehicle_id="BIKE-002",
                    session_id="TRIP-DEMO-002",
                    latitude=13.0475,
                    longitude=80.2681,
                    speed=0.0,
                    gps_fix=True,
                    satellites=7,
                    gps_timestamp=now - timedelta(hours=4, minutes=18),
                    recorded_at=now - timedelta(hours=4, minutes=18),
                )
            )
            db.session.add(
                GpsLocation(
                    location_id="LOC-DEMO-B3-1",
                    vehicle_id="BIKE-003",
                    session_id="TRIP-DEMO-003",
                    latitude=12.9901,
                    longitude=80.2255,
                    speed=0.0,
                    gps_fix=True,
                    satellites=9,
                    gps_timestamp=now - timedelta(hours=1, minutes=30),
                    recorded_at=now - timedelta(hours=1, minutes=30),
                )
            )

        # Sample telemetry & auth logs
        if AuthenticationAttempt.query.count() == 0:
            db.session.add_all(
                [
                    AuthenticationAttempt(
                        vehicle_id="BIKE-001",
                        device_id="PICO-BIKE-001",
                        driver_id="DRV-001",
                        fingerprint_id=1,
                        result="AUTHORISED",
                        reason="Fingerprint matched and stored driving licence validated.",
                        authorised=True,
                        attempted_at=now - timedelta(minutes=22),
                    ),
                    AuthenticationAttempt(
                        vehicle_id="BIKE-001",
                        device_id="PICO-BIKE-001",
                        driver_id="DRV-003",
                        fingerprint_id=3,
                        result="LICENCE_EXPIRED",
                        reason="Driving licence expired (demo record).",
                        authorised=False,
                        attempted_at=now - timedelta(minutes=40),
                    ),
                    AuthenticationAttempt(
                        vehicle_id="BIKE-001",
                        device_id="PICO-BIKE-001",
                        driver_id=None,
                        fingerprint_id=99,
                        result="DRIVER_NOT_REGISTERED",
                        reason="Fingerprint ID 99 is not registered.",
                        authorised=False,
                        attempted_at=now - timedelta(hours=1),
                    ),
                ]
            )

        if SensorTelemetry.query.count() == 0:
            for i in range(6):
                db.session.add(
                    SensorTelemetry(
                        vehicle_id="BIKE-001",
                        session_id="TRIP-DEMO-001",
                        accel_x=0.04 * (i - 2),
                        accel_y=0.03,
                        accel_z=0.99,
                        gyro_x=2.1 + i,
                        gyro_y=-1.4,
                        gyro_z=0.8,
                        accel_magnitude=1.01 + 0.02 * i,
                        gyro_magnitude=3.5 + i * 0.8,
                        recorded_at=now - timedelta(minutes=6 - i),
                    )
                )

        # Sample suspected impact event + mock notification
        if not db.session.get(AccidentEvent, "EVT-DEMO-001"):
            evt = AccidentEvent(
                event_id="EVT-DEMO-001",
                vehicle_id="BIKE-001",
                driver_id="DRV-001",
                session_id="TRIP-DEMO-001",
                event_time=now - timedelta(minutes=7),
                latitude=13.0041,
                longitude=80.2405,
                gps_valid=True,
                accel_x=2.95,
                accel_y=-1.42,
                accel_z=1.80,
                gyro_x=140.0,
                gyro_y=-195.0,
                gyro_z=72.0,
                acceleration_magnitude=3.736,
                gyroscope_magnitude=250.66,
                event_type="MANUAL_SIMULATION",
                event_status="NOTIFICATION_SENT",
                confirmation_status="CONFIRMED",
                notes="Demo simulated suspected-impact button press for dashboard walkthrough.",
                dedup_key="demo-evt-001",
            )
            db.session.add(evt)
            db.session.flush()
            db.session.add(
                Notification(
                    notification_id="NTF-DEMO-001",
                    event_id="EVT-DEMO-001",
                    vehicle_id="BIKE-001",
                    driver_name="Arun Kumar",
                    recipient="+910000000000",
                    message=(
                        "SMART VEHICLE ALERT\n\n"
                        "Suspected impact detected.\n\n"
                        "Vehicle: BIKE-001\nDriver: Arun Kumar\n"
                        "Location: 13.004100, 80.240500\n\n"
                        "Map location:\nhttps://www.google.com/maps?q=13.004100,80.240500"
                    ),
                    provider="mock",
                    notification_status="MOCK_SENT",
                    provider_response='{"mode":"mock","accepted":true,"note":"Demo seed record"}',
                    created_at=now - timedelta(minutes=7),
                )
            )

        db.session.commit()
        return {
            "vehicles": Vehicle.query.count(),
            "drivers": Driver.query.count(),
            "trips": Trip.query.count(),
            "events": AccidentEvent.query.count(),
        }
