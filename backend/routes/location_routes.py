"""Live GPS location query routes for multi-vehicle map tracking."""

from flask import Blueprint, current_app, jsonify, request
from backend.extensions import db
from backend.models import GpsLocation, SystemSetting, Trip, Vehicle
from backend.services.gps_service import get_latest_valid_location
from backend.utils.security import login_required_api

location_bp = Blueprint("locations", __name__)


def _timeout() -> int:
    row = db.session.get(SystemSetting, "heartbeat_timeout_seconds")
    if row:
        try:
            return max(5, int(row.value))
        except ValueError:
            pass
    return int(current_app.config.get("HEARTBEAT_TIMEOUT_SECONDS", 45))


@location_bp.route("/api/vehicles/<vehicle_id>/location", methods=["GET"])
@login_required_api
def get_vehicle_location(vehicle_id: str):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return jsonify({"ok": False, "error": "Vehicle not found."}), 404

    timeout = _timeout()
    max_age = int(current_app.config.get("GPS_MAX_AGE_SECONDS", 120))
    latest = get_latest_valid_location(vehicle_id, max_age_seconds=max_age)

    limit = max(1, min(request.args.get("limit", 40, type=int), 200))
    history = [
        loc.to_dict()
        for loc in GpsLocation.query.filter_by(vehicle_id=vehicle_id, gps_fix=True)
        .order_by(GpsLocation.recorded_at.desc())
        .limit(limit)
        .all()
    ]
    history.reverse()

    active_trip = Trip.query.filter_by(vehicle_id=vehicle_id, trip_status="ACTIVE").first()
    return jsonify(
        {
            "ok": True,
            "vehicle_id": vehicle_id,
            "vehicle_name": vehicle.vehicle_name,
            "connection_status": "ONLINE" if vehicle.is_online(timeout) else "OFFLINE",
            "lock_status": vehicle.lock_status,
            "trip_status": vehicle.trip_status,
            "driver_name": (
                active_trip.driver.full_name
                if (active_trip and active_trip.driver)
                else None
            ),
            "latest_location": latest,
            "history": history,
        }
    )


@location_bp.route("/api/locations/live", methods=["GET"])
@login_required_api
def get_all_live_locations():
    timeout = _timeout()
    max_age = int(current_app.config.get("GPS_MAX_AGE_SECONDS", 120))
    vehicles = Vehicle.query.order_by(Vehicle.vehicle_id.asc()).all()
    items = []
    for v in vehicles:
        latest = get_latest_valid_location(v.vehicle_id, max_age_seconds=max_age)
        active_trip = Trip.query.filter_by(vehicle_id=v.vehicle_id, trip_status="ACTIVE").first()
        items.append(
            {
                "vehicle_id": v.vehicle_id,
                "vehicle_name": v.vehicle_name,
                "registration_number": v.registration_number or "",
                "connection_status": "ONLINE" if v.is_online(timeout) else "OFFLINE",
                "is_online": v.is_online(timeout),
                "lock_status": v.lock_status,
                "trip_status": v.trip_status,
                "driver_name": (
                    active_trip.driver.full_name
                    if (active_trip and active_trip.driver)
                    else "No active driver"
                ),
                "last_seen": v.to_dict(timeout)["last_seen"],
                "latest_location": latest,
            }
        )
    return jsonify({"ok": True, "vehicles": items})
