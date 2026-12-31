"""Driver biometric ID authentication and licence authorization service.

Only numeric fingerprint template IDs returned by the local R307 module are
processed here. Biometric images or templates are NEVER received or stored.
"""

from backend.extensions import db
from backend.models.device import Device
from backend.models.driver import (
    Driver,
    DriverVehicleAssignment,
    FingerprintMapping,
)
from backend.models.trip import AuthenticationAttempt
from backend.models.vehicle import Vehicle
from backend.services.licence_service import validate_driver_licence
from backend.services.trip_service import start_trip


def _log_attempt(
    vehicle_id: str,
    device_id: str,
    fingerprint_id: int | None,
    result: str,
    reason: str,
    authorised: bool,
    driver_id: str | None = None,
) -> AuthenticationAttempt:
    attempt = AuthenticationAttempt(
        vehicle_id=vehicle_id,
        device_id=device_id,
        driver_id=driver_id,
        fingerprint_id=fingerprint_id,
        result=result,
        reason=reason,
        authorised=authorised,
    )
    db.session.add(attempt)
    db.session.commit()
    return attempt


def authenticate_fingerprint(
    device: Device,
    vehicle: Vehicle,
    fingerprint_id: int | None,
    lat: float | None = None,
    lon: float | None = None,
    create_trip: bool = True,
) -> dict:
    """Authenticate a fingerprint ID for the given vehicle and validate licence.

    Fail-closed policy: any missing mapping, inactive driver, unassigned vehicle,
    or invalid/expired/mismatched licence results in authorised=False and the
    vehicle remains LOCKED.
    """
    if fingerprint_id is None or fingerprint_id < 0:
        _log_attempt(
            vehicle.vehicle_id,
            device.device_id,
            fingerprint_id,
            "FINGERPRINT_NOT_RECOGNISED",
            "Fingerprint was not recognised by the R307 sensor.",
            False,
        )
        return {
            "authorised": False,
            "code": "FINGERPRINT_NOT_RECOGNISED",
            "reason": "Fingerprint not recognised locally by R307 sensor.",
            "lcd_line1": "UNAUTHORISED",
            "lcd_line2": "ACCESS DENIED",
            "vehicle_lock_status": "LOCKED",
        }

    # Find enrolled mapping strictly scoped to this vehicle
    mapping = FingerprintMapping.query.filter_by(
        vehicle_id=vehicle.vehicle_id,
        fingerprint_id=int(fingerprint_id),
        enrolment_status="ENROLLED",
    ).first()

    if mapping is None:
        # Check whether the fingerprint ID exists on a different vehicle for a clearer message
        other_mapping = FingerprintMapping.query.filter_by(
            fingerprint_id=int(fingerprint_id), enrolment_status="ENROLLED"
        ).first()
        if other_mapping is not None:
            _log_attempt(
                vehicle.vehicle_id,
                device.device_id,
                int(fingerprint_id),
                "DRIVER_NOT_PERMITTED",
                "Driver fingerprint is not enrolled for this vehicle.",
                False,
                driver_id=other_mapping.driver_id,
            )
            return {
                "authorised": False,
                "code": "DRIVER_NOT_PERMITTED",
                "reason": "Driver is not authorised for this vehicle.",
                "lcd_line1": "NOT PERMITTED",
                "lcd_line2": "VEHICLE LOCKED",
                "vehicle_lock_status": "LOCKED",
            }

        _log_attempt(
            vehicle.vehicle_id,
            device.device_id,
            int(fingerprint_id),
            "DRIVER_NOT_REGISTERED",
            f"No registered driver found for fingerprint ID {fingerprint_id}.",
            False,
        )
        return {
            "authorised": False,
            "code": "DRIVER_NOT_REGISTERED",
            "reason": f"Fingerprint ID {fingerprint_id} is not registered.",
            "lcd_line1": "UNAUTHORISED",
            "lcd_line2": "ACCESS DENIED",
            "vehicle_lock_status": "LOCKED",
        }

    driver = db.session.get(Driver, mapping.driver_id)
    if driver is None or not driver.is_active:
        _log_attempt(
            vehicle.vehicle_id,
            device.device_id,
            int(fingerprint_id),
            "DRIVER_NOT_REGISTERED",
            "Associated driver account is missing or deactivated.",
            False,
            driver_id=mapping.driver_id,
        )
        return {
            "authorised": False,
            "code": "DRIVER_INACTIVE",
            "reason": "Driver account is inactive or missing.",
            "lcd_line1": "DRIVER INACTIVE",
            "lcd_line2": "VEHICLE LOCKED",
            "vehicle_lock_status": "LOCKED",
        }

    assignment = DriverVehicleAssignment.query.filter_by(
        driver_id=driver.driver_id,
        vehicle_id=vehicle.vehicle_id,
        is_active=True,
    ).first()
    if assignment is None:
        _log_attempt(
            vehicle.vehicle_id,
            device.device_id,
            int(fingerprint_id),
            "DRIVER_NOT_PERMITTED",
            f"Driver {driver.full_name} is not assigned to vehicle {vehicle.vehicle_id}.",
            False,
            driver_id=driver.driver_id,
        )
        return {
            "authorised": False,
            "code": "DRIVER_NOT_PERMITTED",
            "reason": f"Driver {driver.full_name} is not assigned to {vehicle.vehicle_id}.",
            "lcd_line1": "NOT PERMITTED",
            "lcd_line2": "VEHICLE LOCKED",
            "vehicle_lock_status": "LOCKED",
        }

    licence_check = validate_driver_licence(driver, vehicle_type=vehicle.vehicle_type)
    if not licence_check["valid"]:
        _log_attempt(
            vehicle.vehicle_id,
            device.device_id,
            int(fingerprint_id),
            licence_check["code"],
            licence_check["reason"],
            False,
            driver_id=driver.driver_id,
        )
        lcd_line1 = (
            "LICENCE EXPIRED"
            if licence_check["code"] == "LICENCE_EXPIRED"
            else "LICENCE INVALID"
        )
        return {
            "authorised": False,
            "code": licence_check["code"],
            "reason": licence_check["reason"],
            "driver": {
                "driver_id": driver.driver_id,
                "full_name": driver.full_name,
            },
            "licence": licence_check,
            "lcd_line1": lcd_line1,
            "lcd_line2": "VEHICLE LOCKED",
            "vehicle_lock_status": "LOCKED",
        }

    # Authorisation succeeded — create trip session if requested
    trip = None
    if create_trip:
        trip = start_trip(
            vehicle=vehicle,
            driver_id=driver.driver_id,
            auth_result="AUTHORISED",
            lat=lat,
            lon=lon,
        )
    else:
        vehicle.lock_status = "UNLOCKED"
        db.session.commit()

    _log_attempt(
        vehicle.vehicle_id,
        device.device_id,
        int(fingerprint_id),
        "AUTHORISED",
        "Fingerprint matched and stored driving licence validated.",
        True,
        driver_id=driver.driver_id,
    )

    return {
        "authorised": True,
        "code": "AUTHORISED",
        "reason": "Driver verified and stored licence record is valid.",
        "driver": {
            "driver_id": driver.driver_id,
            "full_name": driver.full_name,
            "licence_number": driver.licence_number,
            "licence_category": driver.licence_category,
            "licence_expiry_date": driver.licence_expiry_date.isoformat(),
        },
        "licence": licence_check,
        "session_id": trip.session_id if trip else None,
        "vehicle_lock_status": vehicle.lock_status,
        "lcd_line1": "DRIVER VERIFIED",
        "lcd_line2": "VEHICLE UNLOCKED",
    }
