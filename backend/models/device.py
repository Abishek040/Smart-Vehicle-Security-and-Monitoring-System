"""IoT Device controller and remote command queue models."""

import json
from datetime import datetime
from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class Device(db.Model):
    __tablename__ = "devices"

    device_id = db.Column(db.String(48), primary_key=True)
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
        index=True,
    )
    api_token_hash = db.Column(db.String(64), nullable=False)
    token_hint = db.Column(db.String(16), nullable=True)  # last 6 chars for owner display
    device_status = db.Column(db.String(20), nullable=False, default="OFFLINE")  # ONLINE | OFFLINE
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    firmware_version = db.Column(db.String(32), nullable=False, default="1.0.0")
    last_seen = db.Column(db.DateTime, nullable=True, index=True)
    ip_address = db.Column(db.String(64), nullable=True)
    rssi_dbm = db.Column(db.Integer, nullable=True)
    configuration_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    commands = db.relationship(
        "DeviceCommand",
        backref="device",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def configuration(self) -> dict:
        try:
            return json.loads(self.configuration_json or "{}")
        except (TypeError, ValueError):
            return {}

    @configuration.setter
    def configuration(self, value: dict) -> None:
        self.configuration_json = json.dumps(value or {})

    def is_online(self, timeout_seconds: int = 45, now: datetime | None = None) -> bool:
        if not self.is_active or not self.last_seen:
            return False
        ref = now or utc_now()
        delta = (ref - self.last_seen).total_seconds()
        return 0 <= delta <= timeout_seconds

    def to_dict(self, timeout_seconds: int = 45) -> dict:
        online = self.is_online(timeout_seconds=timeout_seconds)
        return {
            "device_id": self.device_id,
            "vehicle_id": self.vehicle_id,
            "device_status": "ONLINE" if online else "OFFLINE",
            "is_online": online,
            "is_active": self.is_active,
            "token_hint": self.token_hint or "",
            "firmware_version": self.firmware_version,
            "last_seen": iso_utc(self.last_seen),
            "ip_address": self.ip_address,
            "rssi_dbm": self.rssi_dbm,
            "configuration": self.configuration,
            "created_at": iso_utc(self.created_at),
            "updated_at": iso_utc(self.updated_at),
        }


class DeviceCommand(db.Model):
    __tablename__ = "device_commands"

    command_id = db.Column(db.String(48), primary_key=True)
    device_id = db.Column(
        db.String(48),
        db.ForeignKey("devices.device_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    command_type = db.Column(
        db.String(40), nullable=False
    )  # ENROL_FINGERPRINT | DELETE_FINGERPRINT | LOCK_VEHICLE | SET_CONFIG | PING
    command_payload = db.Column(db.Text, nullable=False, default="{}")
    command_status = db.Column(
        db.String(24), nullable=False, default="PENDING", index=True
    )  # PENDING | SENT | COMPLETED | FAILED | CANCELLED
    result_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    acknowledged_at = db.Column(db.DateTime, nullable=True)

    @property
    def payload(self) -> dict:
        try:
            return json.loads(self.command_payload or "{}")
        except (TypeError, ValueError):
            return {}

    def to_dict(self) -> dict:
        return {
            "command_id": self.command_id,
            "device_id": self.device_id,
            "command_type": self.command_type,
            "command_payload": self.payload,
            "command_status": self.command_status,
            "result_message": self.result_message,
            "created_at": iso_utc(self.created_at),
            "acknowledged_at": iso_utc(self.acknowledged_at),
        }
