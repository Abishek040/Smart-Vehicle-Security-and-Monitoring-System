"""Suspected impact / accident event processing service with cooldown & dedup."""

import math
import uuid
from datetime import timedelta
from flask import current_app

from backend.extensions import db
from backend.models.accident_event import AccidentEvent
from backend.models.notification import SystemSetting
from backend.models.trip import Trip
from backend.models.vehicle import Vehicle
from backend.services.gps_service import get_latest_valid_location
from backend.services.sms_service import send_accident_notification
from backend.services.trip_service import get_active_trip
from backend.utils.validators import is_valid_gps_coordinates, safe_float, utc_now


def compute_magnitude(x: float | None, y: float | None, z: float | None) -> float:
    vx, vy, vz = float(x or 0.0), float(y or 0.0), float(z or 0.0)
    return math.sqrt(vx * vx + vy * vy + vz * vz)


def record_accident_event(
    vehicle: Vehicle,
    payload: dict,
) -> tuple[AccidentEvent, bool, str | None]:
    """Ingest a suspected impact or manual simulation event.

    Returns: (event, is_duplicate, notification_note)
    """
    # Events buffered on the Pico report how long ago they happened.
    age = min(max(safe_float(payload.get("age_seconds"), 0.0) or 0.0, 0.0), 86400.0)
    now = utc_now() - timedelta(seconds=age)
    row = db.session.get(SystemSetting, "accident_cooldown_seconds")
    cooldown_sec = int(float(row.value)) if row else int(current_app.config.get("ACCIDENT_COOLDOWN_SECONDS", 60))
    event_type = str(payload.get("event_type", "SUSPECTED_IMPACT")).strip().upper()
    if event_type not in {"SUSPECTED_IMPACT", "MANUAL_SIMULATION"}:
        event_type = "SUSPECTED_IMPACT"

    dedup_key = str(payload.get("dedup_key", "")).strip() or None
    if dedup_key:
        existing = AccidentEvent.query.filter_by(
            vehicle_id=vehicle.vehicle_id, dedup_key=dedup_key
        ).first()
        if existing:
            return existing, True, "Duplicate event key ignored."

    # Cooldown window check to prevent repeated alerts for the same bump
    window_start = now - timedelta(seconds=cooldown_sec)
    recent_event = (
        AccidentEvent.query.filter(
            AccidentEvent.vehicle_id == vehicle.vehicle_id,
            AccidentEvent.event_time >= window_start,
            AccidentEvent.event_time <= now + timedelta(seconds=cooldown_sec),
            AccidentEvent.event_status != "CANCELLED",
        )
        .order_by(AccidentEvent.event_time.desc())
        .first()
    )
    if recent_event:
        return recent_event, True, f"Cooldown active ({cooldown_sec}s); duplicate alert prevented."

    # Trip and driver come from our own records, never from another vehicle.
    sid = payload.get("session_id")
    trip = db.session.get(Trip, str(sid)) if sid else None
    if trip is None or trip.vehicle_id != vehicle.vehicle_id:
        trip = get_active_trip(vehicle.vehicle_id)
    session_id = trip.session_id if trip else None
    driver_id = trip.driver_id if trip else None

    ax = safe_float(payload.get("accel_x"))
    ay = safe_float(payload.get("accel_y"))
    az = safe_float(payload.get("accel_z"))
    gx = safe_float(payload.get("gyro_x"))
    gy = safe_float(payload.get("gyro_y"))
    gz = safe_float(payload.get("gyro_z"))

    accel_mag = safe_float(payload.get("acceleration_magnitude"))
    if accel_mag is None:
        accel_mag = compute_magnitude(ax, ay, az)

    gyro_mag = safe_float(payload.get("gyroscope_magnitude"))
    if gyro_mag is None:
        gyro_mag = compute_magnitude(gx, gy, gz)

    lat = safe_float(payload.get("latitude"))
    lon = safe_float(payload.get("longitude"))
    gps_valid = is_valid_gps_coordinates(lat, lon)
    if not gps_valid:
        last_loc = get_latest_valid_location(vehicle.vehicle_id)
        if last_loc:
            lat = last_loc["latitude"]
            lon = last_loc["longitude"]
            gps_valid = True

    confirmed = bool(payload.get("confirmed", False))
    confirmation_status = (
        "CANCELLED"
        if str(payload.get("confirmation_status", "")).upper() == "CANCELLED"
        else ("CONFIRMED" if confirmed else "PENDING_CONFIRMATION")
    )
    event_status = (
        "CANCELLED"
        if confirmation_status == "CANCELLED"
        else ("CONFIRMED" if confirmed else "PENDING_CONFIRMATION")
    )

    event = AccidentEvent(
        event_id=f"EVT-{uuid.uuid4().hex[:10].upper()}",
        vehicle_id=vehicle.vehicle_id,
        driver_id=driver_id,
        session_id=session_id,
        event_time=now,
        latitude=lat if gps_valid else None,
        longitude=lon if gps_valid else None,
        gps_valid=gps_valid,
        accel_x=ax,
        accel_y=ay,
        accel_z=az,
        gyro_x=gx,
        gyro_y=gy,
        gyro_z=gz,
        acceleration_magnitude=accel_mag,
        gyroscope_magnitude=gyro_mag,
        event_type=event_type,
        event_status=event_status,
        confirmation_status=confirmation_status,
        notes=str(payload.get("notes", "")).strip()
        or "Suspected impact reading recorded; verify vehicle status manually.",
        dedup_key=dedup_key,
    )
    db.session.add(event)
    db.session.commit()

    notif_note = None
    if confirmation_status == "CONFIRMED":
        notif = send_accident_notification(event)
        notif_note = f"Notification status: {notif.notification_status}"

    current_app.extensions["cloud"].sync_event(event.to_dict())
    return event, False, notif_note


def update_event_confirmation(event: AccidentEvent, action: str, notes: str | None = None) -> AccidentEvent:
    """Confirm or cancel a pending suspected impact event."""
    normalized = action.strip().upper()
    if notes:
        event.notes = notes.strip()

    if event.confirmation_status == "CANCELLED":
        return event

    if normalized == "CANCEL":
        event.confirmation_status = "CANCELLED"
        event.event_status = "CANCELLED"
        db.session.commit()
        return event

    if normalized == "CONFIRM":
        if event.event_status == "NOTIFICATION_SENT":
            return event
        event.confirmation_status = "CONFIRMED"
        event.event_status = "CONFIRMED"
        db.session.commit()
        send_accident_notification(event)
        return event

    return event
