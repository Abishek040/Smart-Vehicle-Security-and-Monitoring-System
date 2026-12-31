"""Trip session creation, update, and completion service."""

import uuid
from backend.extensions import db
from backend.models.trip import Trip
from backend.models.vehicle import Vehicle
from backend.utils.validators import is_valid_gps_coordinates, utc_now


def _new_session_id() -> str:
    return f"TRIP-{uuid.uuid4().hex[:10].upper()}"


def start_trip(
    vehicle: Vehicle,
    driver_id: str | None,
    auth_result: str = "AUTHORISED",
    lat: float | None = None,
    lon: float | None = None,
) -> Trip:
    """Create a new active trip session and mark vehicle unlocked/in-use.

    If an older ACTIVE trip exists on the same vehicle, close it cleanly as
    INTERRUPTED so each vehicle has at most one active trip.
    """
    now = utc_now()
    existing_active = Trip.query.filter_by(
        vehicle_id=vehicle.vehicle_id, trip_status="ACTIVE"
    ).all()
    for old_trip in existing_active:
        old_trip.trip_status = "INTERRUPTED"
        old_trip.end_time = now

    has_gps = is_valid_gps_coordinates(lat, lon)
    trip = Trip(
        session_id=_new_session_id(),
        vehicle_id=vehicle.vehicle_id,
        driver_id=driver_id,
        start_time=now,
        auth_result=auth_result,
        trip_status="ACTIVE",
        start_lat=float(lat) if has_gps else None,
        start_lon=float(lon) if has_gps else None,
        last_lat=float(lat) if has_gps else None,
        last_lon=float(lon) if has_gps else None,
    )
    db.session.add(trip)

    vehicle.lock_status = "UNLOCKED"
    vehicle.trip_status = "ACTIVE"
    vehicle.updated_at = now
    db.session.commit()
    return trip


def complete_trip(
    vehicle: Vehicle,
    session_id: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
) -> Trip | None:
    """Complete an active trip session and return simulated lock state to LOCKED."""
    now = utc_now()
    trip = None
    if session_id:
        trip = Trip.query.filter_by(
            session_id=session_id, vehicle_id=vehicle.vehicle_id
        ).first()
    if session_id and (trip is None or trip.trip_status != "ACTIVE"):
        return trip  # stale or unknown session: never end a newer trip

    if trip is None:
        trip = (
            Trip.query.filter_by(vehicle_id=vehicle.vehicle_id, trip_status="ACTIVE")
            .order_by(Trip.start_time.desc())
            .first()
        )

    if trip is not None:
        trip.trip_status = "COMPLETED"
        trip.end_time = now
        if is_valid_gps_coordinates(lat, lon):
            trip.last_lat = float(lat)
            trip.last_lon = float(lon)

    vehicle.lock_status = "LOCKED"
    vehicle.trip_status = "INACTIVE"
    vehicle.updated_at = now
    db.session.commit()
    return trip


def get_active_trip(vehicle_id: str) -> Trip | None:
    return (
        Trip.query.filter_by(vehicle_id=vehicle_id, trip_status="ACTIVE")
        .order_by(Trip.start_time.desc())
        .first()
    )
