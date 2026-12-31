"""Tests for stored driving licence validation rules."""

from backend.models import Driver
from backend.extensions import db
from backend.services.licence_service import validate_driver_licence


def test_valid_motorcycle_licence(app):
    with app.app_context():
        drv = db.session.get(Driver, "DRV-001")
        res = validate_driver_licence(drv, "MOTORCYCLE")
        assert res["valid"] is True
        assert res["code"] == "LICENCE_VALID"


def test_expired_licence_rejected(app):
    with app.app_context():
        drv = db.session.get(Driver, "DRV-002")
        res = validate_driver_licence(drv, "MOTORCYCLE")
        assert res["valid"] is False
        assert res["code"] == "LICENCE_EXPIRED"


def test_incorrect_licence_category_rejected(app):
    with app.app_context():
        drv = db.session.get(Driver, "DRV-003")
        res = validate_driver_licence(drv, "MOTORCYCLE")
        assert res["valid"] is False
        assert res["code"] == "CATEGORY_MISMATCH"


def test_suspended_licence_rejected(app):
    with app.app_context():
        drv = db.session.get(Driver, "DRV-001")
        drv.licence_status = "SUSPENDED"
        db.session.commit()
        res = validate_driver_licence(drv, "MOTORCYCLE")
        assert res["valid"] is False
        assert res["code"] == "LICENCE_SUSPENDED"
