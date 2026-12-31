"""Vehicle management REST API routes."""

from flask import Blueprint, current_app, jsonify, request
from backend.extensions import db
from backend.models import (
    AccidentEvent,
    Device,
    Driver,
    DriverVehicleAssignment,
    GpsLocation,
    SensorTelemetry,
    SystemSetting,
    Trip,
    Vehicle,
)
from backend.services.device_service import register_or_get_device
from backend.services.gps_service import get_latest_valid_location
from backend.services.trip_service import complete_trip, get_active_trip
from backend.utils.security import login_required_api
from backend.utils.validators import is_valid_id

vehicle_bp = Blueprint("vehicles", __name__)


def _timeout() -> int:
    row = db.session.get(SystemSetting, "heartbeat_timeout_seconds")
    if row:
        try:
            return max(5, int(row.value))
        except ValueError:
            pass
    return int(current_app.config.get("HEARTBEAT_TIMEOUT_SECONDS", 45))


@vehicle_bp.route("/api/vehicles", methods=["GET"])
@login_required_api
def list_vehicles():
    timeout = _timeout()
    search = (request.args.get("search") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip().upper()

    vehicles = Vehicle.query.order_by(Vehicle.vehicle_id.asc()).all()
    results = []
    for v in vehicles:
        if search and search not in v.vehicle_id.lower() and search not in v.vehicle_name.lower() and search not in (v.registration_number or "").lower():
            continue
        last_loc = get_latest_valid_location(
            v.vehicle_id, max_age_seconds=current_app.config.get("GPS_MAX_AGE_SECONDS", 120)
        )
        active_trip = get_active_trip(v.vehicle_id)
        item = v.to_dict(
            timeout_seconds=timeout,
            include_relations=True,
            last_location=last_loc,
            active_trip=active_trip.to_dict() if active_trip else None,
        )
        if status_filter in {"ONLINE", "OFFLINE"} and item["connection_status"] != status_filter:
            continue
        if status_filter in {"LOCKED", "UNLOCKED"} and item["lock_status"] != status_filter:
            continue
        results.append(item)

    return jsonify({"ok": True, "vehicles": results, "count": len(results)})


@vehicle_bp.route("/api/vehicles", methods=["POST"])
@login_required_api
def create_vehicle():
    data = request.get_json(silent=True) or {}
    vehicle_id = str(data.get("vehicle_id", "")).strip().upper()
    vehicle_name = str(data.get("vehicle_name", "")).strip()
    reg_number = str(data.get("registration_number", "")).strip()
    vehicle_type = str(data.get("vehicle_type", "MOTORCYCLE")).strip().upper()
    device_id = str(data.get("device_id", "")).strip().upper()
    description = str(data.get("description", "")).strip()
    active_status = str(data.get("active_status", "ACTIVE")).strip().upper()

    if not is_valid_id(vehicle_id):
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "vehicle_id must be 2–40 alphanumeric/dash/underscore characters.",
                }
            ),
            400,
        )
    if not vehicle_name:
        return jsonify({"ok": False, "error": "vehicle_name is required."}), 400
    if db.session.get(Vehicle, vehicle_id):
        return (
            jsonify({"ok": False, "error": f"Vehicle ID '{vehicle_id}' already exists."}),
            409,
        )
    if active_status not in {"ACTIVE", "INACTIVE"}:
        active_status = "ACTIVE"

    if device_id:
        if not is_valid_id(device_id):
            return jsonify({"ok": False, "error": "Invalid device_id format."}), 400
        taken = db.session.get(Device, device_id)
        if taken and taken.vehicle_id:
            return jsonify({"ok": False, "error": f"Device '{device_id}' is already assigned to {taken.vehicle_id}."}), 409

    vehicle = Vehicle(
        vehicle_id=vehicle_id,
        vehicle_name=vehicle_name,
        registration_number=reg_number,
        vehicle_type=vehicle_type,
        description=description,
        active_status=active_status,
        lock_status="LOCKED",
        trip_status="INACTIVE",
        is_demo=bool(data.get("is_demo", False)),
    )
    db.session.add(vehicle)
    db.session.commit()

    issued_token = None
    if device_id:
        existing_device = db.session.get(Device, device_id)
        if existing_device:
            if existing_device.vehicle_id and existing_device.vehicle_id != vehicle_id:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "error": f"Device '{device_id}' is already assigned to {existing_device.vehicle_id}.",
                        }
                    ),
                    409,
                )
            existing_device.vehicle_id = vehicle_id
            db.session.commit()
        else:
            _, issued_token = register_or_get_device(
                device_id=device_id, vehicle_id=vehicle_id
            )

    resp = {
        "ok": True,
        "vehicle": vehicle.to_dict(timeout_seconds=_timeout(), include_relations=True),
    }
    if issued_token:
        resp["device_token_once"] = issued_token
        resp["note"] = "Save this device API token securely; it will not be shown again."
    return jsonify(resp), 201


@vehicle_bp.route("/api/vehicles/<vehicle_id>", methods=["GET"])
@login_required_api
def get_vehicle(vehicle_id: str):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"ok": False, "error": "Vehicle not found."}), 404

    timeout = _timeout()
    last_loc = get_latest_valid_location(
        vehicle_id, max_age_seconds=current_app.config.get("GPS_MAX_AGE_SECONDS", 120)
    )
    active_trip = get_active_trip(vehicle_id)
    assigned = [
        db.session.get(Driver, a.driver_id).to_dict(include_mappings=True)
        for a in DriverVehicleAssignment.query.filter_by(
            vehicle_id=vehicle_id, is_active=True
        ).all()
        if db.session.get(Driver, a.driver_id)
    ]
    recent_trips = [
        t.to_dict()
        for t in Trip.query.filter_by(vehicle_id=vehicle_id)
        .order_by(Trip.start_time.desc())
        .limit(10)
        .all()
    ]
    recent_events = [
        e.to_dict()
        for e in AccidentEvent.query.filter_by(vehicle_id=vehicle_id)
        .order_by(AccidentEvent.event_time.desc())
        .limit(10)
        .all()
    ]
    recent_telemetry = [
        s.to_dict()
        for s in SensorTelemetry.query.filter_by(vehicle_id=vehicle_id)
        .order_by(SensorTelemetry.recorded_at.desc())
        .limit(20)
        .all()
    ]
    track = [
        l.to_dict()
        for l in GpsLocation.query.filter_by(vehicle_id=vehicle_id, gps_fix=True)
        .order_by(GpsLocation.recorded_at.desc())
        .limit(50)
        .all()
    ]
    track.reverse()

    return jsonify(
        {
            "ok": True,
            "vehicle": vehicle.to_dict(
                timeout_seconds=timeout,
                include_relations=True,
                last_location=last_loc,
                active_trip=active_trip.to_dict() if active_trip else None,
            ),
            "assigned_drivers": assigned,
            "recent_trips": recent_trips,
            "recent_events": recent_events,
            "recent_telemetry": recent_telemetry,
            "track": track,
        }
    )


@vehicle_bp.route("/api/vehicles/<vehicle_id>", methods=["PUT"])
@login_required_api
def update_vehicle(vehicle_id: str):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"ok": False, "error": "Vehicle not found."}), 404

    data = request.get_json(silent=True) or {}
    if "vehicle_name" in data and str(data["vehicle_name"]).strip():
        vehicle.vehicle_name = str(data["vehicle_name"]).strip()
    if "registration_number" in data:
        vehicle.registration_number = str(data["registration_number"]).strip()
    if "vehicle_type" in data and str(data["vehicle_type"]).strip():
        vehicle.vehicle_type = str(data["vehicle_type"]).strip().upper()
    if "description" in data:
        vehicle.description = str(data["description"]).strip()
    if "active_status" in data:
        status = str(data["active_status"]).strip().upper()
        if status in {"ACTIVE", "INACTIVE"}:
            vehicle.active_status = status

    issued_token = None
    if "device_id" in data:
        new_dev_id = str(data.get("device_id") or "").strip().upper()
        if new_dev_id and not is_valid_id(new_dev_id):
            return jsonify({"ok": False, "error": "Invalid device_id format."}), 400
        if vehicle.device and vehicle.device.device_id != new_dev_id:
            vehicle.device.vehicle_id = None
            db.session.flush()  # release the unique pairing first
        if new_dev_id:
            dev = db.session.get(Device, new_dev_id)
            if dev:
                if dev.vehicle_id and dev.vehicle_id != vehicle_id:
                    return (
                        jsonify(
                            {
                                "ok": False,
                                "error": f"Device '{new_dev_id}' belongs to {dev.vehicle_id}.",
                            }
                        ),
                        409,
                    )
                dev.vehicle_id = vehicle_id
            else:
                _, issued_token = register_or_get_device(
                    device_id=new_dev_id, vehicle_id=vehicle_id
                )

    db.session.commit()
    resp = {
        "ok": True,
        "vehicle": vehicle.to_dict(timeout_seconds=_timeout(), include_relations=True),
    }
    if issued_token:
        resp["device_token_once"] = issued_token
    return jsonify(resp)


@vehicle_bp.route("/api/vehicles/<vehicle_id>", methods=["DELETE"])
@login_required_api
def delete_vehicle(vehicle_id: str):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"ok": False, "error": "Vehicle not found."}), 404

    hard = request.args.get("hard", "0") == "1"
    active = get_active_trip(vehicle_id)
    if active:
        complete_trip(vehicle=vehicle, session_id=active.session_id)

    if hard:
        history = (Trip, AccidentEvent, GpsLocation)
        if any(m.query.filter_by(vehicle_id=vehicle_id).first() for m in history):
            return jsonify({"ok": False, "error": "Vehicle has history; deactivate it instead."}), 409
        if vehicle.device:
            vehicle.device.vehicle_id = None
        db.session.delete(vehicle)
        db.session.commit()
        return jsonify({"ok": True, "message": f"Vehicle {vehicle_id} deleted."})

    vehicle.active_status = "INACTIVE"
    vehicle.lock_status = "LOCKED"
    db.session.commit()
    return jsonify({"ok": True, "message": f"Vehicle {vehicle_id} deactivated."})
