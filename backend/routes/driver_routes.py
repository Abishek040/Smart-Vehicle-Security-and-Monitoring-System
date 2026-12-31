"""Driver management, licence listing, and fingerprint enrolment workflow APIs."""

import uuid
from flask import Blueprint, jsonify, request
from backend.extensions import db
from backend.models import (
    Driver,
    DriverVehicleAssignment,
    FingerprintMapping,
    Vehicle,
)
from backend.services.device_service import enqueue_command
from backend.utils.security import login_required_api
from backend.utils.validators import (
    is_valid_email,
    is_valid_id,
    is_valid_phone,
    parse_iso_date,
    safe_int,
)

driver_bp = Blueprint("drivers", __name__)


def _sync_assignments(driver_id: str, vehicle_ids: list[str]) -> None:
    clean_ids = {str(v).strip().upper() for v in vehicle_ids if str(v).strip()}
    existing = DriverVehicleAssignment.query.filter_by(driver_id=driver_id).all()
    existing_map = {a.vehicle_id: a for a in existing}

    for vid, assign in existing_map.items():
        assign.is_active = vid in clean_ids

    for vid in clean_ids:
        if vid not in existing_map and db.session.get(Vehicle, vid):
            db.session.add(
                DriverVehicleAssignment(driver_id=driver_id, vehicle_id=vid, is_active=True)
            )


@driver_bp.route("/api/drivers", methods=["GET"])
@login_required_api
def list_drivers():
    search = (request.args.get("search") or "").strip().lower()
    drivers = Driver.query.order_by(Driver.full_name.asc()).all()
    items = []
    for d in drivers:
        if (
            search
            and search not in d.full_name.lower()
            and search not in d.driver_id.lower()
            and search not in d.licence_number.lower()
        ):
            continue
        items.append(d.to_dict(include_mappings=True))
    return jsonify({"ok": True, "drivers": items, "count": len(items)})


@driver_bp.route("/api/drivers", methods=["POST"])
@login_required_api
def create_driver():
    data = request.get_json(silent=True) or {}
    driver_id = str(data.get("driver_id", "")).strip().upper()
    full_name = str(data.get("full_name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    email = str(data.get("email", "")).strip() or None
    licence_number = str(data.get("licence_number", "")).strip().upper()
    licence_category = str(data.get("licence_category", "MCWG")).strip().upper()
    expiry_date = parse_iso_date(data.get("licence_expiry_date"))
    licence_status = str(data.get("licence_status", "ACTIVE")).strip().upper()
    vehicle_ids = data.get("assigned_vehicle_ids") or []

    if not is_valid_id(driver_id):
        return jsonify({"ok": False, "error": "Invalid driver_id format."}), 400
    if not full_name:
        return jsonify({"ok": False, "error": "full_name is required."}), 400
    if not is_valid_phone(phone):
        return jsonify({"ok": False, "error": "Valid phone number is required."}), 400
    if not is_valid_email(email):
        return jsonify({"ok": False, "error": "Invalid email address."}), 400
    if not licence_number:
        return jsonify({"ok": False, "error": "licence_number is required."}), 400
    if expiry_date is None:
        return jsonify({"ok": False, "error": "Valid licence_expiry_date (YYYY-MM-DD) is required."}), 400
    if db.session.get(Driver, driver_id):
        return jsonify({"ok": False, "error": f"Driver ID '{driver_id}' already exists."}), 409
    if Driver.query.filter_by(licence_number=licence_number).first():
        return jsonify({"ok": False, "error": f"Licence number '{licence_number}' is already registered."}), 409
    if licence_status not in {"ACTIVE", "SUSPENDED", "REVOKED"}:
        licence_status = "ACTIVE"

    driver = Driver(
        driver_id=driver_id,
        full_name=full_name,
        phone=phone,
        email=email,
        licence_number=licence_number,
        licence_category=licence_category,
        licence_expiry_date=expiry_date,
        licence_status=licence_status,
        is_active=True,
    )
    db.session.add(driver)
    db.session.flush()

    if isinstance(vehicle_ids, list):
        _sync_assignments(driver_id, vehicle_ids)

    db.session.commit()
    return jsonify({"ok": True, "driver": driver.to_dict(include_mappings=True)}), 201


@driver_bp.route("/api/drivers/<driver_id>", methods=["GET"])
@login_required_api
def get_driver(driver_id: str):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"ok": False, "error": "Driver not found."}), 404
    return jsonify({"ok": True, "driver": driver.to_dict(include_mappings=True)})


@driver_bp.route("/api/drivers/<driver_id>", methods=["PUT"])
@login_required_api
def update_driver(driver_id: str):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"ok": False, "error": "Driver not found."}), 404

    data = request.get_json(silent=True) or {}
    if "full_name" in data and str(data["full_name"]).strip():
        driver.full_name = str(data["full_name"]).strip()
    if "phone" in data:
        if not is_valid_phone(data["phone"]):
            return jsonify({"ok": False, "error": "Invalid phone number."}), 400
        driver.phone = str(data["phone"]).strip()
    if "email" in data:
        email = str(data["email"] or "").strip() or None
        if not is_valid_email(email):
            return jsonify({"ok": False, "error": "Invalid email address."}), 400
        driver.email = email
    if "licence_number" in data and str(data["licence_number"]).strip():
        new_lic = str(data["licence_number"]).strip().upper()
        clash = Driver.query.filter(
            Driver.licence_number == new_lic, Driver.driver_id != driver_id
        ).first()
        if clash:
            return jsonify({"ok": False, "error": "Licence number already in use."}), 409
        driver.licence_number = new_lic
    if "licence_category" in data and str(data["licence_category"]).strip():
        driver.licence_category = str(data["licence_category"]).strip().upper()
    if "licence_expiry_date" in data:
        exp = parse_iso_date(data["licence_expiry_date"])
        if exp is None:
            return jsonify({"ok": False, "error": "Invalid expiry date format."}), 400
        driver.licence_expiry_date = exp
    if "licence_status" in data:
        status = str(data["licence_status"]).strip().upper()
        if status in {"ACTIVE", "SUSPENDED", "REVOKED"}:
            driver.licence_status = status
    if "is_active" in data:
        driver.is_active = bool(data["is_active"])
    if "assigned_vehicle_ids" in data and isinstance(data["assigned_vehicle_ids"], list):
        _sync_assignments(driver_id, data["assigned_vehicle_ids"])

    db.session.commit()
    return jsonify({"ok": True, "driver": driver.to_dict(include_mappings=True)})


@driver_bp.route("/api/drivers/<driver_id>", methods=["DELETE"])
@login_required_api
def delete_driver(driver_id: str):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"ok": False, "error": "Driver not found."}), 404
    driver.is_active = False
    db.session.commit()
    return jsonify({"ok": True, "message": f"Driver {driver_id} deactivated."})


@driver_bp.route("/api/drivers/<driver_id>/enrol-fingerprint", methods=["POST"])
@login_required_api
def enrol_fingerprint(driver_id: str):
    """Initiate remote R307 enrolment command OR manual local template ID mapping.

    Biometric templates stay strictly inside the R307 hardware module.
    """
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return jsonify({"ok": False, "error": "Driver not found."}), 404

    data = request.get_json(silent=True) or {}
    vehicle_id = str(data.get("vehicle_id", "")).strip().upper()
    mode = str(data.get("mode", "REMOTE")).strip().upper()
    manual_fp_id = safe_int(data.get("fingerprint_id"))

    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"ok": False, "error": "Valid target vehicle_id is required."}), 400

    # Ensure driver is assigned to this vehicle
    assign = DriverVehicleAssignment.query.filter_by(
        driver_id=driver_id, vehicle_id=vehicle_id
    ).first()
    if assign is None:
        db.session.add(
            DriverVehicleAssignment(driver_id=driver_id, vehicle_id=vehicle_id, is_active=True)
        )
    else:
        assign.is_active = True

    if mode in {"MANUAL_LOCAL", "SIMULATION"}:
        if manual_fp_id is None or not (0 <= manual_fp_id <= 999):
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Manual/simulation enrolment requires fingerprint_id between 0 and 999.",
                    }
                ),
                400,
            )
        clash = FingerprintMapping.query.filter(
            FingerprintMapping.vehicle_id == vehicle_id,
            FingerprintMapping.fingerprint_id == manual_fp_id,
            FingerprintMapping.driver_id != driver_id,
            FingerprintMapping.enrolment_status == "ENROLLED",
        ).first()
        if clash:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": f"Fingerprint slot #{manual_fp_id} is already mapped to another driver on {vehicle_id}.",
                    }
                ),
                409,
            )

        # Free the slot from stale (failed/pending) mappings of other drivers.
        for stale in FingerprintMapping.query.filter(
            FingerprintMapping.vehicle_id == vehicle_id,
            FingerprintMapping.fingerprint_id == manual_fp_id,
            FingerprintMapping.driver_id != driver_id,
        ).all():
            stale.fingerprint_id = None
        db.session.flush()

        mapping = FingerprintMapping.query.filter_by(
            driver_id=driver_id, vehicle_id=vehicle_id
        ).first()
        if mapping is None:
            mapping = FingerprintMapping(
                mapping_id=f"FPM-{uuid.uuid4().hex[:10].upper()}",
                driver_id=driver_id,
                vehicle_id=vehicle_id,
            )
            db.session.add(mapping)
        mapping.fingerprint_id = manual_fp_id
        mapping.enrolment_status = "ENROLLED"
        mapping.enrolment_mode = mode
        db.session.commit()
        return jsonify(
            {
                "ok": True,
                "mode": mode,
                "mapping": mapping.to_dict(),
                "message": (
                    f"Mapped local R307 slot #{manual_fp_id} to {driver.full_name} on {vehicle_id}. "
                    "No biometric template was uploaded."
                ),
            }
        )

    # REMOTE mode: queue enrolment command for the connected Pico 2 W
    device = vehicle.device
    if not device:
        return (
            jsonify(
                {
                    "ok": False,
                    "error": f"Vehicle {vehicle_id} has no paired Pico 2 W device. Assign a device or use Manual/Local Enrolment mode.",
                }
            ),
            400,
        )

    # Suggest next free slot ID on this vehicle (1..200)
    used_slots = {
        m.fingerprint_id
        for m in FingerprintMapping.query.filter_by(vehicle_id=vehicle_id).all()
        if m.fingerprint_id is not None
    }
    mapping = FingerprintMapping.query.filter_by(
        driver_id=driver_id, vehicle_id=vehicle_id
    ).first()
    if mapping is not None and mapping.fingerprint_id is not None:
        suggested_slot = mapping.fingerprint_id  # overwrite the driver's own slot
    elif manual_fp_id is not None and 0 <= manual_fp_id <= 999 and manual_fp_id not in used_slots:
        suggested_slot = manual_fp_id
    else:
        suggested_slot = next((n for n in range(1, 200) if n not in used_slots), None)
    if suggested_slot is None:
        return jsonify({"ok": False, "error": "No free fingerprint slot on this vehicle."}), 409
    if mapping is None:
        mapping = FingerprintMapping(
            mapping_id=f"FPM-{uuid.uuid4().hex[:10].upper()}",
            driver_id=driver_id,
            vehicle_id=vehicle_id,
        )
        db.session.add(mapping)
    mapping.fingerprint_id = suggested_slot
    mapping.enrolment_status = "PENDING"
    mapping.enrolment_mode = "REMOTE"
    db.session.commit()

    cmd = enqueue_command(
        device_id=device.device_id,
        command_type="ENROL_FINGERPRINT",
        payload={
            "driver_id": driver_id,
            "driver_name": driver.full_name,
            "vehicle_id": vehicle_id,
            "mapping_id": mapping.mapping_id,
            "suggested_slot_id": suggested_slot,
        },
    )
    return jsonify(
        {
            "ok": True,
            "mode": "REMOTE",
            "mapping": mapping.to_dict(),
            "command": cmd.to_dict(),
            "message": (
                f"Enrolment command queued for {device.device_id} (slot #{suggested_slot}). "
                "Driver must physically place their finger on the R307 sensor."
            ),
        }
    )


@driver_bp.route("/api/licences", methods=["GET"])
@login_required_api
def list_licences():
    status_filter = (request.args.get("status") or "").strip().upper()
    drivers = Driver.query.order_by(Driver.licence_expiry_date.asc()).all()
    records = []
    for d in drivers:
        eff = d.effective_licence_status()
        if status_filter and eff != status_filter:
            continue
        records.append(
            {
                "driver_id": d.driver_id,
                "driver_name": d.full_name,
                "licence_number": d.licence_number,
                "licence_category": d.licence_category,
                "licence_expiry_date": d.licence_expiry_date.isoformat(),
                "stored_status": d.licence_status,
                "effective_status": eff,
                "is_valid": eff == "VALID",
                "assigned_vehicles": [
                    a.vehicle_id for a in d.assignments.filter_by(is_active=True).all()
                ],
                "last_validation_at": d.to_dict(include_mappings=False)[
                    "last_licence_validation_at"
                ],
                "verification_source": "Owner-managed stored record (non-government demo)",
            }
        )
    return jsonify({"ok": True, "licences": records, "count": len(records)})
