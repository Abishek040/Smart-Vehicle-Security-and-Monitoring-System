"""Configurable SMS gateway service adapter (Mock, Textbee, Fast2SMS).

Never claims SMS delivery when the upstream provider only confirms request
acceptance. Keeps all secrets strictly in environment variables.
"""

import json
import uuid
import requests
from backend.utils.validators import is_valid_phone
from flask import current_app

from backend.extensions import db
from backend.models.accident_event import AccidentEvent
from backend.models.notification import Notification, SystemSetting


def _get_setting(key: str, fallback: str) -> str:
    row = db.session.get(SystemSetting, key)
    if row and row.value.strip() and row.value.strip() != "+910000000000":
        return row.value.strip()
    return fallback


def format_accident_alert_message(event: AccidentEvent) -> str:
    """Build standard SMS alert message for a suspected impact event."""
    driver_name = event.driver.full_name if event.driver else "Unknown / Unassigned"
    ts_str = event.event_time.strftime("%Y-%m-%d %H:%M:%S UTC")

    if event.gps_valid and event.latitude is not None and event.longitude is not None:
        loc_line = f"Location: {event.latitude:.6f}, {event.longitude:.6f}"
        map_line = f"Map location:\nhttps://www.google.com/maps?q={event.latitude:.6f},{event.longitude:.6f}"
    else:
        loc_line = "Location: GPS SIGNAL UNAVAILABLE"
        map_line = "Map location: Not available at event time"

    return (
        "SMART VEHICLE ALERT\n\n"
        "Suspected impact detected.\n\n"
        f"Vehicle: {event.vehicle_id}\n"
        f"Driver: {driver_name}\n"
        f"Event time: {ts_str}\n"
        f"{loc_line}\n\n"
        f"{map_line}\n\n"
        "Please check the vehicle status."
    )


def _post(url, **kwargs):
    """POST with one retry, only when no connection was made (no double SMS)."""
    try:
        return requests.post(url, **kwargs)
    except requests.ConnectTimeout:
        return requests.post(url, **kwargs)


def _send_via_mock(recipient: str, message: str) -> tuple[str, str]:
    return (
        "MOCK_SENT",
        json.dumps(
            {
                "mode": "mock",
                "accepted": True,
                "recipient": recipient,
                "note": "Local mock SMS mode — no external SMS was transmitted.",
            }
        ),
    )


def _send_via_textbee(recipient: str, message: str) -> tuple[str, str]:
    api_key = current_app.config.get("SMS_API_KEY", "")
    device_id = current_app.config.get("SMS_DEVICE_ID", "")
    base_url = current_app.config.get("TEXTBEE_BASE_URL", "https://api.textbee.dev/api/v1").rstrip("/")

    if not api_key or not device_id:
        return (
            "FAILED",
            json.dumps({"error": "Textbee SMS_API_KEY or SMS_DEVICE_ID is not configured."}),
        )

    url = f"{base_url}/gateway/devices/{device_id}/send-sms"
    headers = {"x-api-key": api_key, "Content-Type": "application/json"}
    payload = {"recipients": [recipient], "message": message}
    try:
        resp = _post(url, headers=headers, json=payload, timeout=10)
        body_text = resp.text[:500]
        if 200 <= resp.status_code < 300:
            # Never claim delivered — provider only accepted the send request
            return "REQUEST_ACCEPTED", json.dumps({"http_status": resp.status_code, "body": body_text})
        return "FAILED", json.dumps({"http_status": resp.status_code, "body": body_text})
    except requests.RequestException as exc:
        return "FAILED", json.dumps({"error": str(exc)})


def _send_via_fast2sms(recipient: str, message: str) -> tuple[str, str]:
    api_key = current_app.config.get("SMS_API_KEY", "")
    route = current_app.config.get("FAST2SMS_ROUTE", "q")
    if not api_key:
        return (
            "FAILED",
            json.dumps({"error": "Fast2SMS SMS_API_KEY is not configured."}),
        )

    digits = "".join(ch for ch in recipient if ch.isdigit())
    # Fast2SMS expects 10-digit Indian mobile numbers
    number = digits[-10:] if len(digits) >= 10 else digits
    headers = {"authorization": api_key, "Content-Type": "application/json"}
    payload = {
        "route": route,
        "message": message,
        "numbers": number,
    }
    try:
        resp = _post(
            "https://www.fast2sms.com/dev/bulkV2",
            headers=headers,
            json=payload,
            timeout=10,
        )
        body_text = resp.text[:500]
        try:
            rejected = resp.json().get("return") is False
        except (ValueError, AttributeError):
            rejected = False
        if 200 <= resp.status_code < 300 and not rejected:
            return "REQUEST_ACCEPTED", json.dumps({"http_status": resp.status_code, "body": body_text})
        return "FAILED", json.dumps({"http_status": resp.status_code, "body": body_text})
    except requests.RequestException as exc:
        return "FAILED", json.dumps({"error": str(exc)})


def send_sms_message(
    recipient: str,
    message: str,
    vehicle_id: str | None = None,
    event_id: str | None = None,
    driver_name: str | None = None,
    provider_override: str | None = None,
) -> Notification:
    """Dispatch an SMS via the configured provider adapter and record history."""
    provider = (
        provider_override or current_app.config.get("SMS_PROVIDER", "mock")
    ).strip().lower()

    if not is_valid_phone(recipient) or recipient == "+910000000000":
        if provider != "mock":
            status, response_text = "FAILED", json.dumps({"error": "Owner phone number is missing or invalid."})
            provider_to_call = None
        else:
            provider_to_call = provider
    else:
        provider_to_call = provider

    if provider_to_call is None:
        pass
    elif provider == "textbee":
        status, response_text = _send_via_textbee(recipient, message)
    elif provider == "fast2sms":
        status, response_text = _send_via_fast2sms(recipient, message)
    elif provider == "mock":
        status, response_text = _send_via_mock(recipient, message)
    else:
        status = "FAILED"
        response_text = json.dumps({"error": f"Unsupported SMS provider: {provider}"})

    notif = Notification(
        notification_id=f"NTF-{uuid.uuid4().hex[:10].upper()}",
        event_id=event_id,
        vehicle_id=vehicle_id,
        driver_name=driver_name,
        recipient=recipient,
        message=message,
        provider=provider,
        notification_status=status,
        provider_response=response_text,
    )
    db.session.add(notif)
    db.session.commit()
    return notif


def send_accident_notification(event: AccidentEvent) -> Notification:
    """Send at most one SMS alert per suspected impact event (duplicate guard)."""
    existing = Notification.query.filter(
        Notification.event_id == event.event_id,
        Notification.notification_status.in_(["MOCK_SENT", "REQUEST_ACCEPTED"]),
    ).first()
    if existing:
        return existing

    recipient = _get_setting(
        "owner_phone_number", current_app.config.get("OWNER_PHONE_NUMBER", "+910000000000")
    )
    message = format_accident_alert_message(event)
    driver_name = event.driver.full_name if event.driver else "Unknown / Unassigned"

    notif = send_sms_message(
        recipient=recipient,
        message=message,
        vehicle_id=event.vehicle_id,
        event_id=event.event_id,
        driver_name=driver_name,
    )

    if notif.notification_status in {"MOCK_SENT", "REQUEST_ACCEPTED"}:
        event.event_status = "NOTIFICATION_SENT"
    else:
        event.event_status = "NOTIFICATION_FAILED"
    db.session.commit()
    return notif
