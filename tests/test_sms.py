"""Tests for SMS gateway adapter (mock mode and failure handling)."""

from backend.services.sms_service import send_sms_message


def test_mock_sms_dispatch_recorded(app):
    with app.app_context():
        notif = send_sms_message(
            recipient="+919876543210",
            message="SMART VEHICLE ALERT TEST",
            vehicle_id="BIKE-001",
            provider_override="mock",
        )
        assert notif.notification_status == "MOCK_SENT"
        assert notif.provider == "mock"


def test_sms_failure_when_provider_key_missing(app):
    with app.app_context():
        notif = send_sms_message(
            recipient="+919876543210",
            message="Test Textbee without key",
            vehicle_id="BIKE-001",
            provider_override="textbee",
        )
        assert notif.notification_status == "FAILED"
        assert "not configured" in notif.provider_response


def test_sms_failure_for_unknown_provider(app):
    with app.app_context():
        notif = send_sms_message(
            recipient="+919876543210",
            message="Test invalid provider",
            provider_override="nonexistent_gateway",
        )
        assert notif.notification_status == "FAILED"
