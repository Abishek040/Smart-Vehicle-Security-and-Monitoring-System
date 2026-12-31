"""Dashboard HTML page routes and summary/settings JSON APIs."""

from flask import Blueprint, current_app, jsonify, render_template, request
from backend.extensions import db
from backend.models import (
    AccidentEvent,
    AuthenticationAttempt,
    Device,
    DeviceCommand,
    Driver,
    Notification,
    SystemSetting,
    Trip,
    Vehicle,
)
from backend.services.gps_service import get_latest_valid_location
from backend.utils.security import login_required_api, login_required_page

dashboard_bp = Blueprint("dashboard", __name__)


from backend.utils.validators import is_valid_phone, safe_float


def _heartbeat_timeout() -> int:
    row = db.session.get(SystemSetting, "heartbeat_timeout_seconds")
    if row:
        try:
            return max(5, int(row.value))
        except ValueError:
            pass
    return int(current_app.config.get("HEARTBEAT_TIMEOUT_SECONDS", 45))


# ---------------- HTML Pages ----------------


@dashboard_bp.route("/")
@login_required_page
def overview_page():
    return render_template("dashboard.html", active_page="overview")


@dashboard_bp.route("/vehicles")
@login_required_page
def vehicles_page():
    return render_template("vehicles.html", active_page="vehicles")


@dashboard_bp.route("/vehicles/<vehicle_id>")
@login_required_page
def vehicle_details_page(vehicle_id: str):
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        return render_template("vehicles.html", active_page="vehicles", not_found_id=vehicle_id), 404
    return render_template(
        "vehicle_details.html", active_page="vehicles", vehicle_id=vehicle_id
    )


@dashboard_bp.route("/drivers")
@login_required_page
def drivers_page():
    return render_template("drivers.html", active_page="drivers")


@dashboard_bp.route("/drivers/<driver_id>")
@login_required_page
def driver_details_page(driver_id: str):
    driver = db.session.get(Driver, driver_id)
    if not driver:
        return render_template("drivers.html", active_page="drivers", not_found_id=driver_id), 404
    return render_template(
        "driver_details.html", active_page="drivers", driver_id=driver_id
    )


@dashboard_bp.route("/licences")
@login_required_page
def licences_page():
    return render_template("licences.html", active_page="licences")


@dashboard_bp.route("/live-tracking")
@login_required_page
def live_tracking_page():
    return render_template("live_tracking.html", active_page="tracking")


@dashboard_bp.route("/trips")
@login_required_page
def trips_page():
    return render_template("trips.html", active_page="trips")


@dashboard_bp.route("/events")
@login_required_page
def events_page():
    return render_template("events.html", active_page="events")


@dashboard_bp.route("/notifications")
@login_required_page
def notifications_page():
    return render_template("notifications.html", active_page="notifications")


@dashboard_bp.route("/devices")
@login_required_page
def devices_page():
    return render_template("devices.html", active_page="devices")


@dashboard_bp.route("/settings")
@login_required_page
def settings_page():
    return render_template("settings.html", active_page="settings")


# ---------------- Dashboard JSON APIs ----------------


@dashboard_bp.route("/api/health", methods=["GET"])
def api_health():
    return jsonify(
        {
            "ok": True,
            "service": "Smart Vehicle Security & Monitoring System",
            "mode": current_app.config.get("SYSTEM_MODE", "SIMULATION"),
        }
    )


@dashboard_bp.route("/api/dashboard/summary", methods=["GET"])
@login_required_api
def api_dashboard_summary():
    timeout = _heartbeat_timeout()
    vehicles = Vehicle.query.order_by(Vehicle.vehicle_id.asc()).all()
    online_count = sum(1 for v in vehicles if v.is_online(timeout_seconds=timeout))
    offline_count = len(vehicles) - online_count
    locked_count = sum(1 for v in vehicles if v.lock_status == "LOCKED")
    unlocked_count = sum(1 for v in vehicles if v.lock_status == "UNLOCKED")

    drivers_count = Driver.query.filter_by(is_active=True).count()
    active_trips = Trip.query.filter_by(trip_status="ACTIVE").count()
    total_events = AccidentEvent.query.count()
    pending_events = AccidentEvent.query.filter_by(
        confirmation_status="PENDING_CONFIRMATION"
    ).count()

    latest_locations = []
    for v in vehicles:
        loc = get_latest_valid_location(
            v.vehicle_id, max_age_seconds=current_app.config.get("GPS_MAX_AGE_SECONDS", 120)
        )
        if loc:
            latest_locations.append(
                {
                    **loc,
                    "vehicle_name": v.vehicle_name,
                    "connection_status": "ONLINE" if v.is_online(timeout) else "OFFLINE",
                    "lock_status": v.lock_status,
                }
            )

    recent_auth = [
        a.to_dict()
        for a in AuthenticationAttempt.query.order_by(
            AuthenticationAttempt.attempted_at.desc()
        )
        .limit(8)
        .all()
    ]
    recent_events = [
        e.to_dict()
        for e in AccidentEvent.query.order_by(AccidentEvent.event_time.desc())
        .limit(5)
        .all()
    ]
    recent_notifications = [
        n.to_dict()
        for n in Notification.query.order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    ]
    vehicle_statuses = [v.to_dict(timeout_seconds=timeout) for v in vehicles[:10]]

    # Build combined recent activity feed
    activity = []
    for a in recent_auth[:4]:
        activity.append(
            {
                "type": "AUTH",
                "status": "success" if a["authorised"] else "danger",
                "title": f"{a['vehicle_id']} — {a['result'].replace('_', ' ')}",
                "detail": a["reason"],
                "timestamp": a["attempted_at"],
            }
        )
    for e in recent_events[:4]:
        activity.append(
            {
                "type": "EVENT",
                "status": "warning" if e["confirmation_status"] == "PENDING_CONFIRMATION" else "danger",
                "title": f"{e['vehicle_id']} — {e['event_type'].replace('_', ' ')}",
                "detail": f"Accel {e['acceleration_magnitude']} g | Status: {e['event_status']}",
                "timestamp": e["event_time"],
            }
        )
    activity.sort(key=lambda item: item["timestamp"] or "", reverse=True)

    return jsonify(
        {
            "ok": True,
            "system_mode": current_app.config.get("SYSTEM_MODE", "SIMULATION"),
            "sms_provider": current_app.config.get("SMS_PROVIDER", "mock"),
            "firebase_enabled": bool(current_app.config.get("FIREBASE_ENABLED", False)),
            "heartbeat_timeout_seconds": timeout,
            "summary": {
                "total_vehicles": len(vehicles),
                "online_vehicles": online_count,
                "offline_vehicles": offline_count,
                "locked_vehicles": locked_count,
                "unlocked_vehicles": unlocked_count,
                "registered_drivers": drivers_count,
                "active_trips": active_trips,
                "total_events": total_events,
                "pending_events": pending_events,
                "notifications_count": Notification.query.count(),
                "devices_count": Device.query.count(),
                "pending_commands": DeviceCommand.query.filter_by(
                    command_status="PENDING"
                ).count(),
            },
            "vehicles": vehicle_statuses,
            "latest_locations": latest_locations,
            "recent_auth": recent_auth,
            "recent_events": recent_events,
            "recent_notifications": recent_notifications,
            "recent_activity": activity[:8],
        }
    )


@dashboard_bp.route("/api/settings", methods=["GET"])
@login_required_api
def api_get_settings():
    rows = SystemSetting.query.order_by(SystemSetting.key.asc()).all()
    return jsonify(
        {
            "ok": True,
            "settings": [r.to_dict() for r in rows],
            "runtime": {
                "system_mode": current_app.config.get("SYSTEM_MODE", "SIMULATION"),
                "sms_provider": current_app.config.get("SMS_PROVIDER", "mock"),
                "sms_api_key_configured": bool(current_app.config.get("SMS_API_KEY")),
                "firebase_enabled": bool(current_app.config.get("FIREBASE_ENABLED", False)),
                "database_backend": (
                    "SQLite"
                    if "sqlite" in current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
                    else "External SQL"
                ),
            },
        }
    )


@dashboard_bp.route("/api/settings", methods=["PUT"])
@login_required_api
def api_update_settings():
    data = request.get_json(silent=True) or {}
    allowed_keys = {
        "owner_phone_number",
        "heartbeat_timeout_seconds",
        "gps_reporting_interval_seconds",
        "impact_accel_threshold_g",
        "impact_gyro_threshold_dps",
        "accident_cooldown_seconds",
        "event_confirmation_window_seconds",
    }
    limits = {
        "heartbeat_timeout_seconds": (20, 600),
        "gps_reporting_interval_seconds": (2, 300),
        "impact_accel_threshold_g": (1.5, 7.5),
        "impact_gyro_threshold_dps": (50, 490),
        "accident_cooldown_seconds": (5, 3600),
        "event_confirmation_window_seconds": (5, 120),
    }
    for key, value in data.items():  # validate everything before saving anything
        if key in limits:
            low, high = limits[key]
            number = safe_float(value)
            if number is None or not low <= number <= high:
                return jsonify({"ok": False, "error": f"{key} must be between {low} and {high}."}), 400
        if key == "owner_phone_number" and not is_valid_phone(str(value).strip()):
            return jsonify({"ok": False, "error": "Invalid owner phone number."}), 400
    updated = []
    for key, value in data.items():
        if key not in allowed_keys:
            continue
        row = db.session.get(SystemSetting, key)
        if row is None:
            row = SystemSetting(key=key, value=str(value).strip())
            db.session.add(row)
        else:
            row.value = str(value).strip()
        updated.append(key)
    db.session.commit()
    return jsonify({"ok": True, "updated": updated})
