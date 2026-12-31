"""Suspected accident event listing and confirmation/cancellation routes."""

from flask import Blueprint, jsonify, request
from backend.extensions import db
from backend.models import AccidentEvent
from backend.services.accident_service import update_event_confirmation
from backend.utils.security import login_required_api

event_bp = Blueprint("events", __name__)


@event_bp.route("/api/events", methods=["GET"])
@login_required_api
def list_events():
    vehicle_id = (request.args.get("vehicle_id") or "").strip().upper()
    status = (request.args.get("status") or "").strip().upper()

    query = AccidentEvent.query
    if vehicle_id:
        query = query.filter(AccidentEvent.vehicle_id == vehicle_id)
    if status:
        query = query.filter(AccidentEvent.event_status == status)

    events = query.order_by(AccidentEvent.event_time.desc()).limit(200).all()
    return jsonify(
        {
            "ok": True,
            "events": [e.to_dict() for e in events],
            "count": len(events),
        }
    )


@event_bp.route("/api/events/<event_id>", methods=["GET"])
@login_required_api
def get_event(event_id: str):
    event = db.session.get(AccidentEvent, event_id)
    if not event:
        return jsonify({"ok": False, "error": "Event not found."}), 404
    return jsonify({"ok": True, "event": event.to_dict()})


@event_bp.route("/api/events/<event_id>/confirm", methods=["POST"])
@login_required_api
def confirm_event(event_id: str):
    event = db.session.get(AccidentEvent, event_id)
    if not event:
        return jsonify({"ok": False, "error": "Event not found."}), 404
    data = request.get_json(silent=True) or {}
    updated = update_event_confirmation(event, "CONFIRM", notes=data.get("notes"))
    return jsonify({"ok": True, "event": updated.to_dict()})


@event_bp.route("/api/events/<event_id>/cancel", methods=["POST"])
@login_required_api
def cancel_event(event_id: str):
    event = db.session.get(AccidentEvent, event_id)
    if not event:
        return jsonify({"ok": False, "error": "Event not found."}), 404
    data = request.get_json(silent=True) or {}
    updated = update_event_confirmation(event, "CANCEL", notes=data.get("notes"))
    return jsonify({"ok": True, "event": updated.to_dict()})
