"""GPS ingestion and latest-location lookup service."""

import uuid
from flask import current_app
from backend.extensions import db
from backend.models.location import GpsLocation
from backend.models.trip import Trip
from backend.utils.validators import (
    is_valid_gps_coordinates,
    iso_utc,
    parse_iso_datetime,
    safe_float,
    safe_int,
    utc_now,
)


def record_gps_location(
    vehicle_id: str,
    latitude,
    longitude,
    session_id: str | None = None,
    speed=None,
    gps_fix: bool = True,
    satellites=None,
    gps_timestamp=None,
) -> tuple[GpsLocation | None, str | None]:
    """Validate and persist a GPS reading. Strictly rejects (0,0) and invalid fixes."""
    if not gps_fix:
        return None, "GPS fix unavailable; reading not stored as a valid coordinate."

    if not is_valid_gps_coordinates(latitude, longitude):
        return None, "Invalid GPS coordinates (out of range or zero coordinate rejected)."

    lat_f = float(latitude)
    lon_f = float(longitude)
    spd_f = safe_float(speed)
    if spd_f is not None and spd_f < 0:
        spd_f = 0.0
    sats = safe_int(satellites)
    if sats is not None and sats < 0:
        sats = 0

    parsed_ts = (
        gps_timestamp
        if hasattr(gps_timestamp, "isoformat")
        else parse_iso_datetime(str(gps_timestamp)) if gps_timestamp else None
    )

    trip = db.session.get(Trip, session_id) if session_id else None
    if trip is None or trip.vehicle_id != vehicle_id:
        session_id = None

    loc = GpsLocation(
        location_id=f"LOC-{uuid.uuid4().hex[:12].upper()}",
        vehicle_id=vehicle_id,
        session_id=session_id,
        latitude=lat_f,
        longitude=lon_f,
        speed=spd_f,
        gps_fix=True,
        satellites=sats,
        gps_timestamp=parsed_ts,
        recorded_at=utc_now(),
    )
    db.session.add(loc)

    if session_id:
        if trip:
            if trip.start_lat is None or trip.start_lon is None:
                trip.start_lat = lat_f
                trip.start_lon = lon_f
            trip.last_lat = lat_f
            trip.last_lon = lon_f

    db.session.commit()
    current_app.extensions["cloud"].sync_location(loc.to_dict())
    return loc, None


def get_latest_valid_location(vehicle_id: str, max_age_seconds: int = 120) -> dict | None:
    """Return the latest valid GPS coordinate for a vehicle including staleness age."""
    loc = (
        GpsLocation.query.filter_by(vehicle_id=vehicle_id, gps_fix=True)
        .order_by(GpsLocation.recorded_at.desc())
        .first()
    )
    if not loc:
        return None
    age_seconds = max(0, int((utc_now() - loc.recorded_at).total_seconds()))
    return {
        "location_id": loc.location_id,
        "vehicle_id": loc.vehicle_id,
        "session_id": loc.session_id,
        "latitude": round(loc.latitude, 6),
        "longitude": round(loc.longitude, 6),
        "speed": round(loc.speed, 2) if loc.speed is not None else None,
        "satellites": loc.satellites,
        "gps_fix": loc.gps_fix,
        "recorded_at": iso_utc(loc.recorded_at),
        "age_seconds": age_seconds,
        "is_stale": age_seconds > max_age_seconds,
    }
