"""Trip history and manual trip completion routes."""

from flask import Blueprint, jsonify, request
from backend.extensions import db
from backend.models import Trip, Vehicle
from backend.services.trip_service import complete_trip
from backend.utils.security import login_required_api
from backend.utils.validators import parse_iso_date

trip_bp = Blueprint("trips", __name__)


@trip_bp.route("/api/trips", methods=["GET"])
@login_required_api
def list_trips():
    vehicle_id = (request.args.get("vehicle_id") or "").strip().upper()
    driver_id = (request.args.get("driver_id") or "").strip().upper()
    status = (request.args.get("status") or "").strip().upper()
    date_from = parse_iso_date(request.args.get("date_from"))
    date_to = parse_iso_date(request.args.get("date_to"))

    query = Trip.query
    if vehicle_id:
        query = query.filter(Trip.vehicle_id == vehicle_id)
    if driver_id:
        query = query.filter(Trip.driver_id == driver_id)
    if status:
        query = query.filter(Trip.trip_status == status)

    trips = query.order_by(Trip.start_time.desc()).limit(200).all()
    results = []
    for t in trips:
        if date_from and t.start_time.date() < date_from:
            continue
        if date_to and t.start_time.date() > date_to:
            continue
        results.append(t.to_dict())

    return jsonify({"ok": True, "trips": results, "count": len(results)})


@trip_bp.route("/api/trips/<session_id>/complete", methods=["POST"])
@login_required_api
def owner_complete_trip(session_id: str):
    trip = db.session.get(Trip, session_id)
    if not trip:
        return jsonify({"ok": False, "error": "Trip session not found."}), 404
    vehicle = db.session.get(Vehicle, trip.vehicle_id)
    updated = complete_trip(vehicle=vehicle, session_id=session_id)
    return jsonify({"ok": True, "trip": updated.to_dict() if updated else None})
