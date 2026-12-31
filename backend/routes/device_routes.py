"""Device (Raspberry Pi Pico 2 W) telemetry, auth, enrolment, and command APIs."""

import math
from flask import Blueprint, current_app, g, jsonify, request
from backend.extensions import db, limiter
from backend.models import (
    Device,
    DeviceCommand,
    FingerprintMapping,
    SensorTelemetry,
    SystemSetting,
    Trip,
    Vehicle,
)
from backend.services.accident_service import record_accident_event, update_event_confirmation
from backend.services.authentication_service import authenticate_fingerprint
from backend.services.device_service import (
    acknowledge_command,
    enqueue_command,
    fetch_pending_commands,
    record_heartbeat,
    register_or_get_device,
    rotate_device_token,
)
from backend.services.gps_service import record_gps_location
from backend.services.trip_service import complete_trip
from backend.utils.security import device_auth_required, login_required_api
from backend.utils.validators import is_valid_id, safe_float, safe_int

device_bp = Blueprint("devices", __name__)


def _heartbeat_timeout() -> int:
    row = db.session.get(SystemSetting, "heartbeat_timeout_seconds")
    if row:
        try:
            return max(5, int(row.value))
        except ValueError:
            pass
    return int(current_app.config.get("HEARTBEAT_TIMEOUT_SECONDS", 45))


def _device_config() -> dict:
    """Detection settings edited on the dashboard, delivered to the Pico."""
    keys = (
        "impact_accel_threshold_g",
        "impact_gyro_threshold_dps",
        "event_confirmation_window_seconds",
        "accident_cooldown_seconds",
        "gps_reporting_interval_seconds",
    )
    out = {}
    for key in keys:
        row = db.session.get(SystemSetting, key)
        value = safe_float(row.value) if row else None
        if value is not None:
            out[key] = value
    return out


# ---------------- Owner Device Management APIs ----------------


@device_bp.route("/api/devices", methods=["GET"])
@login_required_api
def list_devices():
    timeout = _heartbeat_timeout()
    devices = Device.query.order_by(Device.device_id.asc()).all()
    commands = (
        DeviceCommand.query.order_by(DeviceCommand.created_at.desc()).limit(20).all()
    )
    return jsonify(
        {
            "ok": True,
            "devices": [d.to_dict(timeout_seconds=timeout) for d in devices],
            "recent_commands": [c.to_dict() for c in commands],
        }
    )


@device_bp.route("/api/device/register", methods=["POST"])
@login_required_api
def register_device():
    """Owner-only device registration returning a one-time API token."""
    data = request.get_json(silent=True) or {}
    device_id = str(data.get("device_id", "")).strip().upper()
    vehicle_id = str(data.get("vehicle_id") or "").strip().upper() or None
    firmware_version = str(data.get("firmware_version", "1.0.0")).strip()

    if not is_valid_id(device_id):
        return jsonify({"ok": False, "error": "Invalid device_id format."}), 400
    if db.session.get(Device, device_id):
        return jsonify({"ok": False, "error": f"Device '{device_id}' already registered."}), 409
    if vehicle_id:
        vehicle = db.session.get(Vehicle, vehicle_id)
        if not vehicle:
            return jsonify({"ok": False, "error": f"Vehicle '{vehicle_id}' not found."}), 404
        if vehicle.device is not None:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": f"Vehicle '{vehicle_id}' already has device '{vehicle.device.device_id}'.",
                    }
                ),
                409,
            )

    device, raw_token = register_or_get_device(
        device_id=device_id,
        vehicle_id=vehicle_id,
        firmware_version=firmware_version,
    )
    return (
        jsonify(
            {
                "ok": True,
                "device": device.to_dict(timeout_seconds=_heartbeat_timeout()),
                "device_token_once": raw_token,
                "warning": "Store this token inside firmware/config.py. It cannot be viewed again.",
            }
        ),
        201,
    )


@device_bp.route("/api/devices/<device_id>/rotate-token", methods=["POST"])
@login_required_api
def rotate_token(device_id: str):
    device = db.session.get(Device, device_id)
    if not device:
        return jsonify({"ok": False, "error": "Device not found."}), 404
    raw_token = rotate_device_token(device)
    return jsonify(
        {
            "ok": True,
            "device_id": device.device_id,
            "device_token_once": raw_token,
            "token_hint": device.token_hint,
        }
    )


@device_bp.route("/api/devices/<device_id>/commands", methods=["POST"])
@login_required_api
def create_device_command(device_id: str):
    device = db.session.get(Device, device_id)
    if not device:
        return jsonify({"ok": False, "error": "Device not found."}), 404
    data = request.get_json(silent=True) or {}
    cmd_type = str(data.get("command_type", "PING")).strip().upper()
    payload = data.get("payload") if isinstance(data.get("payload"), dict) else {}
    cmd = enqueue_command(device_id=device_id, command_type=cmd_type, payload=payload)
    return jsonify({"ok": True, "command": cmd.to_dict()}), 201


# ---------------- Authenticated Pico 2 W Device APIs ----------------


def _resolve_device_vehicle(device: Device, requested_vid: str | None = None) -> tuple[Vehicle | None, str | None]:
    vid = (requested_vid or "").strip().upper() or device.vehicle_id
    if not vid:
        return None, "Device is not paired with any vehicle."
    if device.vehicle_id and vid != device.vehicle_id:
        return None, f"Device {device.device_id} is not authorised to act for vehicle {vid}."
    vehicle = db.session.get(Vehicle, vid)
    if not vehicle or vehicle.active_status != "ACTIVE":
        return None, f"Vehicle {vid} not found or inactive."
    return vehicle, None


@device_bp.route("/api/device/heartbeat", methods=["POST"])
@device_auth_required
@limiter.limit("120 per minute")
def device_heartbeat():
    device: Device = g.authenticated_device
    data = request.get_json(silent=True) or {}
    record_heartbeat(
        device,
        firmware_version=data.get("firmware_version"),
        ip_address=request.remote_addr,
        rssi_dbm=data.get("rssi_dbm"),
    )
    vehicle = db.session.get(Vehicle, device.vehicle_id) if device.vehicle_id else None
    return jsonify(
        {
            "ok": True,
            "device_id": device.device_id,
            "vehicle_id": device.vehicle_id,
            "status": "ONLINE",
            "lock_status": vehicle.lock_status if vehicle else "LOCKED",
            "trip_status": vehicle.trip_status if vehicle else "INACTIVE",
            "config": _device_config(),
            "pending_commands_count": DeviceCommand.query.filter_by(
                device_id=device.device_id, command_status="PENDING"
            ).count(),
        }
    )


@device_bp.route("/api/device/authentication", methods=["POST"])
@device_auth_required
@limiter.limit("60 per minute")
def device_authentication():
    """Verify local R307 fingerprint ID and stored driving licence (fail-closed)."""
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    vehicle, err = _resolve_device_vehicle(device, data.get("vehicle_id"))
    if err:
        return jsonify({"ok": False, "authorised": False, "error": err}), 403

    fp_id = safe_int(data.get("fingerprint_id"))
    lat = safe_float(data.get("latitude"))
    lon = safe_float(data.get("longitude"))
    create_trip = bool(data.get("create_trip", True))

    result = authenticate_fingerprint(
        device=device,
        vehicle=vehicle,
        fingerprint_id=fp_id,
        lat=lat,
        lon=lon,
        create_trip=create_trip,
    )
    status_code = 200 if result["authorised"] else 403
    return jsonify({"ok": True, "vehicle_id": vehicle.vehicle_id, **result}), status_code


@device_bp.route("/api/device/trip/end", methods=["POST"])
@device_auth_required
def device_end_trip():
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    vehicle, err = _resolve_device_vehicle(device, data.get("vehicle_id"))
    if err:
        return jsonify({"ok": False, "error": err}), 403

    trip = complete_trip(
        vehicle=vehicle,
        session_id=data.get("session_id"),
        lat=safe_float(data.get("latitude")),
        lon=safe_float(data.get("longitude")),
    )
    return jsonify(
        {
            "ok": True,
            "vehicle_lock_status": vehicle.lock_status,
            "trip_status": vehicle.trip_status,
            "trip": trip.to_dict() if trip else None,
            "lcd_line1": "TRIP COMPLETED",
            "lcd_line2": "SYSTEM LOCKED",
        }
    )


@device_bp.route("/api/device/gps", methods=["POST"])
@device_auth_required
@limiter.limit("120 per minute")
def device_gps():
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    vehicle, err = _resolve_device_vehicle(device, data.get("vehicle_id"))
    if err:
        return jsonify({"ok": False, "error": err}), 403

    gps_fix = bool(data.get("gps_fix", True))
    loc, msg = record_gps_location(
        vehicle_id=vehicle.vehicle_id,
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        session_id=data.get("session_id"),
        speed=data.get("speed"),
        gps_fix=gps_fix,
        satellites=data.get("satellites"),
        gps_timestamp=data.get("gps_timestamp"),
    )
    if loc is None:
        return (
            jsonify(
                {
                    "ok": False,
                    "stored": False,
                    "error": msg or "Invalid GPS data rejected.",
                }
            ),
            400,
        )
    return jsonify({"ok": True, "stored": True, "location": loc.to_dict()}), 201


@device_bp.route("/api/device/sensor-data", methods=["POST"])
@device_auth_required
@limiter.limit("120 per minute")
def device_sensor_data():
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    vehicle, err = _resolve_device_vehicle(device, data.get("vehicle_id"))
    if err:
        return jsonify({"ok": False, "error": err}), 403

    ax = safe_float(data.get("accel_x"), 0.0) or 0.0
    ay = safe_float(data.get("accel_y"), 0.0) or 0.0
    az = safe_float(data.get("accel_z"), 1.0) or 1.0
    gx = safe_float(data.get("gyro_x"), 0.0) or 0.0
    gy = safe_float(data.get("gyro_y"), 0.0) or 0.0
    gz = safe_float(data.get("gyro_z"), 0.0) or 0.0

    accel_mag = safe_float(data.get("acceleration_magnitude"))
    if accel_mag is None:
        accel_mag = math.sqrt(ax * ax + ay * ay + az * az)
    gyro_mag = safe_float(data.get("gyroscope_magnitude"))
    if gyro_mag is None:
        gyro_mag = math.sqrt(gx * gx + gy * gy + gz * gz)

    sid = data.get("session_id")
    trip = db.session.get(Trip, str(sid)) if sid else None
    if trip is None or trip.vehicle_id != vehicle.vehicle_id:
        sid = None

    row = SensorTelemetry(
        vehicle_id=vehicle.vehicle_id,
        session_id=sid,
        accel_x=ax,
        accel_y=ay,
        accel_z=az,
        gyro_x=gx,
        gyro_y=gy,
        gyro_z=gz,
        accel_magnitude=accel_mag,
        gyro_magnitude=gyro_mag,
    )
    db.session.add(row)
    db.session.commit()
    return jsonify({"ok": True, "telemetry": row.to_dict()}), 201


@device_bp.route("/api/device/accident-event", methods=["POST"])
@device_auth_required
def device_accident_event():
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    vehicle, err = _resolve_device_vehicle(device, data.get("vehicle_id"))
    if err:
        return jsonify({"ok": False, "error": err}), 403

    event, is_dup, note = record_accident_event(vehicle=vehicle, payload=data)
    return (
        jsonify(
            {
                "ok": True,
                "duplicate": is_dup,
                "note": note,
                "event": event.to_dict(),
            }
        ),
        200 if is_dup else 201,
    )


@device_bp.route("/api/device/accident-event/<event_id>/confirm", methods=["POST"])
@device_auth_required
def device_confirm_accident_event(event_id: str):
    """Allow Pico confirm/cancel physical button to update a pending event."""
    device: Device = g.authenticated_device
    from backend.models import AccidentEvent

    event = db.session.get(AccidentEvent, event_id)
    if not event or event.vehicle_id != device.vehicle_id:
        return jsonify({"ok": False, "error": "Event not found for this device."}), 404
    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "CONFIRM")).upper()
    updated = update_event_confirmation(event, action, notes=data.get("notes"))
    return jsonify({"ok": True, "event": updated.to_dict()})


@device_bp.route("/api/device/commands", methods=["GET"])
@device_auth_required
def device_get_commands():
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)
    commands = fetch_pending_commands(device.device_id)
    return jsonify({"ok": True, "commands": [c.to_dict() for c in commands]})


@device_bp.route("/api/device/command-ack", methods=["POST"])
@device_auth_required
def device_command_ack():
    """Acknowledge remote commands including ENROL_FINGERPRINT results."""
    device: Device = g.authenticated_device
    record_heartbeat(device, ip_address=request.remote_addr)

    data = request.get_json(silent=True) or {}
    command_id = str(data.get("command_id", "")).strip()
    status = str(data.get("status", "")).strip().upper()
    if status not in {"COMPLETED", "FAILED"}:
        return jsonify({"ok": False, "error": "status must be COMPLETED or FAILED."}), 400
    result_message = str(data.get("result_message", "")).strip()
    result_payload = data.get("result") if isinstance(data.get("result"), dict) else {}

    cmd = db.session.get(DeviceCommand, command_id)
    if not cmd or cmd.device_id != device.device_id:
        return jsonify({"ok": False, "error": "Command not found for this device."}), 404

    if cmd.command_status not in {"PENDING", "SENT"}:
        return jsonify({"ok": True, "command": cmd.to_dict()})  # already acknowledged

    acknowledge_command(cmd, status=status, result_message=result_message)

    # Update FingerprintMapping automatically after remote R307 enrolment finishes
    if cmd.command_type == "ENROL_FINGERPRINT":
        mapping_id = cmd.payload.get("mapping_id")
        mapping = db.session.get(FingerprintMapping, mapping_id) if mapping_id else None
        slot = safe_int(cmd.payload.get("suggested_slot_id"))
        if mapping and mapping.fingerprint_id == slot:
            # ENROLLED only when the sensor reports the slot we asked for.
            proven = status == "COMPLETED" and safe_int(result_payload.get("fingerprint_id")) == slot
            mapping.enrolment_status = "ENROLLED" if proven else "FAILED"
            db.session.commit()
    elif cmd.command_type == "DELETE_FINGERPRINT" and status == "COMPLETED":
        for m in FingerprintMapping.query.filter_by(
            vehicle_id=device.vehicle_id,
            fingerprint_id=safe_int(cmd.payload.get("fingerprint_id")),
        ).all():
            m.enrolment_status = "REVOKED"
        db.session.commit()

    return jsonify({"ok": True, "command": cmd.to_dict()})
