"""Stored driving licence eligibility validation service.

NOTE: This validates only against the owner's stored demo/project records in the
database. It does NOT connect to any official government licence registry.
"""

from datetime import date
from backend.extensions import db
from backend.models.driver import Driver
from backend.utils.validators import is_licence_category_allowed, utc_now


def validate_driver_licence(driver: Driver | None, vehicle_type: str = "MOTORCYCLE") -> dict:
    """Validate stored driver licence eligibility for a given vehicle type.

    Returns a structured dict containing:
      - valid (bool)
      - code (str)
      - reason (str)
      - licence_status (str)
      - expiry_date (str | None)
    """
    if driver is None:
        return {
            "valid": False,
            "code": "DRIVER_NOT_FOUND",
            "reason": "Driver record does not exist.",
            "licence_status": "MISSING",
            "expiry_date": None,
        }

    if not driver.is_active:
        return {
            "valid": False,
            "code": "DRIVER_INACTIVE",
            "reason": "Driver account is deactivated.",
            "licence_status": driver.licence_status,
            "expiry_date": driver.licence_expiry_date.isoformat()
            if driver.licence_expiry_date
            else None,
        }

    if not driver.licence_number or not driver.licence_expiry_date:
        return {
            "valid": False,
            "code": "LICENCE_MISSING",
            "reason": "No driving licence record found.",
            "licence_status": "MISSING",
            "expiry_date": None,
        }

    now = utc_now()
    driver.last_licence_validation_at = now
    db.session.flush()

    if driver.licence_status in {"SUSPENDED", "REVOKED"}:
        return {
            "valid": False,
            "code": f"LICENCE_{driver.licence_status}",
            "reason": f"Stored driving licence is {driver.licence_status.lower()}.",
            "licence_status": driver.licence_status,
            "expiry_date": driver.licence_expiry_date.isoformat(),
        }

    if driver.licence_expiry_date < date.today():
        return {
            "valid": False,
            "code": "LICENCE_EXPIRED",
            "reason": f"Driving licence expired on {driver.licence_expiry_date.isoformat()}.",
            "licence_status": "EXPIRED",
            "expiry_date": driver.licence_expiry_date.isoformat(),
        }

    if not is_licence_category_allowed(driver.licence_category, vehicle_type):
        return {
            "valid": False,
            "code": "CATEGORY_MISMATCH",
            "reason": (
                f"Licence category '{driver.licence_category}' is not permitted "
                f"for vehicle type '{vehicle_type}'."
            ),
            "licence_status": "CATEGORY_MISMATCH",
            "expiry_date": driver.licence_expiry_date.isoformat(),
        }

    return {
        "valid": True,
        "code": "LICENCE_VALID",
        "reason": "Stored driving licence record is active and eligible.",
        "licence_status": "VALID",
        "expiry_date": driver.licence_expiry_date.isoformat(),
    }
