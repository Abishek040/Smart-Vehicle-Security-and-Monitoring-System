"""Shared pytest fixtures for Smart Vehicle Security & Monitoring tests."""

from datetime import date, timedelta
import pytest

from backend.app import create_app
from backend.config import TestingConfig
from backend.database.init_db import ensure_owner_account
from backend.extensions import db
from backend.models import (
    Device,
    Driver,
    DriverVehicleAssignment,
    FingerprintMapping,
    Vehicle,
)
from backend.utils.security import hash_device_token

TOKEN_B1 = "test_token_bike_001"
TOKEN_B2 = "test_token_bike_002"


@pytest.fixture
def app():
    application = create_app(TestingConfig)
    with application.app_context():
        ensure_owner_account("owner", "owner@test.local", "StrongPass123!")

        v1 = Vehicle(vehicle_id="BIKE-001", vehicle_name="My Bike", vehicle_type="MOTORCYCLE")
        v2 = Vehicle(vehicle_id="BIKE-002", vehicle_name="Family Bike", vehicle_type="MOTORCYCLE")
        db.session.add_all([v1, v2])
        db.session.flush()

        d1 = Device(
            device_id="PICO-BIKE-001",
            vehicle_id="BIKE-001",
            api_token_hash=hash_device_token(TOKEN_B1),
            token_hint=TOKEN_B1[-6:],
        )
        d2 = Device(
            device_id="PICO-BIKE-002",
            vehicle_id="BIKE-002",
            api_token_hash=hash_device_token(TOKEN_B2),
            token_hint=TOKEN_B2[-6:],
        )
        db.session.add_all([d1, d2])

        valid_drv = Driver(
            driver_id="DRV-001",
            full_name="Arun Kumar",
            phone="+919876543210",
            licence_number="TN09VALID001",
            licence_category="MCWG",
            licence_expiry_date=date.today() + timedelta(days=365),
            licence_status="ACTIVE",
        )
        expired_drv = Driver(
            driver_id="DRV-002",
            full_name="Expired Rider",
            phone="+919876543211",
            licence_number="TN09EXP002",
            licence_category="MCWG",
            licence_expiry_date=date.today() - timedelta(days=10),
            licence_status="ACTIVE",
        )
        mismatch_drv = Driver(
            driver_id="DRV-003",
            full_name="Car Only Driver",
            phone="+919876543212",
            licence_number="TN09CAR003",
            licence_category="LMV",
            licence_expiry_date=date.today() + timedelta(days=365),
            licence_status="ACTIVE",
        )
        unassigned_drv = Driver(
            driver_id="DRV-004",
            full_name="Unassigned Rider",
            phone="+919876543213",
            licence_number="TN09UNA004",
            licence_category="MCWG",
            licence_expiry_date=date.today() + timedelta(days=365),
            licence_status="ACTIVE",
        )
        db.session.add_all([valid_drv, expired_drv, mismatch_drv, unassigned_drv])
        db.session.flush()

        db.session.add_all([
            DriverVehicleAssignment(driver_id="DRV-001", vehicle_id="BIKE-001", is_active=True),
            DriverVehicleAssignment(driver_id="DRV-002", vehicle_id="BIKE-001", is_active=True),
            DriverVehicleAssignment(driver_id="DRV-003", vehicle_id="BIKE-001", is_active=True),
            DriverVehicleAssignment(driver_id="DRV-004", vehicle_id="BIKE-002", is_active=True),
            FingerprintMapping(mapping_id="M1", driver_id="DRV-001", vehicle_id="BIKE-001", fingerprint_id=1, enrolment_status="ENROLLED"),
            FingerprintMapping(mapping_id="M2", driver_id="DRV-002", vehicle_id="BIKE-001", fingerprint_id=2, enrolment_status="ENROLLED"),
            FingerprintMapping(mapping_id="M3", driver_id="DRV-003", vehicle_id="BIKE-001", fingerprint_id=3, enrolment_status="ENROLLED"),
            FingerprintMapping(mapping_id="M4", driver_id="DRV-004", vehicle_id="BIKE-002", fingerprint_id=4, enrolment_status="ENROLLED"),
        ])
        db.session.commit()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def owner_client(client):
    resp = client.post("/api/auth/login", json={"username": "owner", "password": "StrongPass123!"})
    assert resp.status_code == 200
    return client


def device_headers(device_id="PICO-BIKE-001", token=TOKEN_B1):
    return {"X-Device-ID": device_id, "X-Device-Token": token}
