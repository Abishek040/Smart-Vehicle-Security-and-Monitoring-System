"""SMS notification history and test-alert routes."""

from flask import Blueprint, current_app, jsonify, request
from backend.extensions import db
from backend.models import Notification, SystemSetting
from backend.services.sms_service import send_sms_message
from backend.utils.security import login_required_api
from backend.utils.validators import is_valid_phone

notification_bp = Blueprint("notifications", __name__)


@notification_bp.route("/api/notifications", methods=["GET"])
@login_required_api
def list_notifications():
    vehicle_id = (request.args.get("vehicle_id") or "").strip().upper()
    status = (request.args.get("status") or "").strip().upper()

    query = Notification.query
    if vehicle_id:
        query = query.filter(Notification.vehicle_id == vehicle_id)
    if status:
        query = query.filter(Notification.notification_status == status)

    rows = query.order_by(Notification.created_at.desc()).limit(200).all()
    recipient_row = db.session.get(SystemSetting, "owner_phone_number")
    return jsonify(
        {
            "ok": True,
            "notifications": [n.to_dict() for n in rows],
            "count": len(rows),
            "provider": current_app.config.get("SMS_PROVIDER", "mock"),
            "configured_recipient": (
                recipient_row.value
                if recipient_row
                else current_app.config.get("OWNER_PHONE_NUMBER", "")
            ),
        }
    )


@notification_bp.route("/api/notifications/test", methods=["POST"])
@login_required_api
def send_test_notification():
    data = request.get_json(silent=True) or {}
    recipient_row = db.session.get(SystemSetting, "owner_phone_number")
    recipient = str(
        data.get("recipient")
        or (recipient_row.value if recipient_row else "")
        or current_app.config.get("OWNER_PHONE_NUMBER", "")
    ).strip()

    if not is_valid_phone(recipient):
        return jsonify({"ok": False, "error": "Provide a valid recipient phone number."}), 400

    msg = (
        "SMART VEHICLE ALERT (TEST)\n\n"
        "This is a test notification from your Smart Vehicle Security & Monitoring dashboard."
    )
    notif = send_sms_message(
        recipient=recipient,
        message=msg,
        vehicle_id=None,
        event_id=None,
        driver_name="System Test",
    )
    return jsonify({"ok": True, "notification": notif.to_dict()})
