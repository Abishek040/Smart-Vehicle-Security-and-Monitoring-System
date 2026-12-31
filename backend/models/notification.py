"""SMS Notification history and persisted SystemSetting models."""

from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class Notification(db.Model):
    __tablename__ = "notifications"

    notification_id = db.Column(db.String(48), primary_key=True)
    event_id = db.Column(
        db.String(48),
        db.ForeignKey("accident_events.event_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    driver_name = db.Column(db.String(120), nullable=True)
    recipient = db.Column(db.String(32), nullable=False)
    message = db.Column(db.Text, nullable=False)
    provider = db.Column(db.String(32), nullable=False, default="mock")
    notification_status = db.Column(
        db.String(32), nullable=False, default="PENDING", index=True
    )  # PENDING | MOCK_SENT | REQUEST_ACCEPTED | FAILED | SKIPPED_DUPLICATE
    provider_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    def to_dict(self) -> dict:
        return {
            "notification_id": self.notification_id,
            "event_id": self.event_id,
            "vehicle_id": self.vehicle_id,
            "driver_name": self.driver_name or "Unknown",
            "recipient": self.recipient,
            "message": self.message,
            "provider": self.provider,
            "notification_status": self.notification_status,
            "provider_response": self.provider_response or "",
            "created_at": iso_utc(self.created_at),
        }


class SystemSetting(db.Model):
    """Owner-editable non-secret settings (SMS recipient, thresholds, timeouts)."""

    __tablename__ = "system_settings"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, nullable=False, default="")
    description = db.Column(db.String(200), nullable=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    def to_dict(self) -> dict:
        return {
            "key": self.key,
            "value": self.value,
            "description": self.description or "",
            "updated_at": iso_utc(self.updated_at),
        }
