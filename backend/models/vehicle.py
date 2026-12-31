"""Vehicle entity supporting multi-vehicle management."""

from datetime import datetime
from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class Vehicle(db.Model):
    __tablename__ = "vehicles"

    vehicle_id = db.Column(db.String(40), primary_key=True)
    vehicle_name = db.Column(db.String(120), nullable=False)
    registration_number = db.Column(db.String(40), nullable=True, index=True)
    vehicle_type = db.Column(db.String(32), nullable=False, default="MOTORCYCLE")
    description = db.Column(db.Text, nullable=True)
    active_status = db.Column(db.String(20), nullable=False, default="ACTIVE")  # ACTIVE | INACTIVE
    lock_status = db.Column(db.String(20), nullable=False, default="LOCKED")  # LOCKED | UNLOCKED
    trip_status = db.Column(db.String(20), nullable=False, default="INACTIVE")  # INACTIVE | ACTIVE
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    device = db.relationship("Device", backref="vehicle", uselist=False, lazy="joined")
    assignments = db.relationship(
        "DriverVehicleAssignment",
        backref="vehicle",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    fingerprint_mappings = db.relationship(
        "FingerprintMapping",
        backref="vehicle",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    trips = db.relationship("Trip", backref="vehicle", lazy="dynamic")
    locations = db.relationship("GpsLocation", backref="vehicle", lazy="dynamic")
    events = db.relationship("AccidentEvent", backref="vehicle", lazy="dynamic")

    def is_online(self, timeout_seconds: int = 45, now: datetime | None = None) -> bool:
        """Strictly compute online status from device heartbeat recency."""
        if not self.device or not self.device.is_active or not self.device.last_seen:
            return False
        ref = now or utc_now()
        delta = (ref - self.device.last_seen).total_seconds()
        return 0 <= delta <= timeout_seconds

    def to_dict(
        self,
        timeout_seconds: int = 45,
        include_relations: bool = False,
        last_location: dict | None = None,
        active_trip: dict | None = None,
    ) -> dict:
        online = self.is_online(timeout_seconds=timeout_seconds)
        data = {
            "vehicle_id": self.vehicle_id,
            "vehicle_name": self.vehicle_name,
            "registration_number": self.registration_number or "",
            "vehicle_type": self.vehicle_type,
            "description": self.description or "",
            "active_status": self.active_status,
            "lock_status": self.lock_status,
            "trip_status": self.trip_status,
            "connection_status": "ONLINE" if online else "OFFLINE",
            "is_online": online,
            "is_demo": self.is_demo,
            "device_id": self.device.device_id if self.device else None,
            "last_seen": iso_utc(self.device.last_seen) if self.device else None,
            "firmware_version": self.device.firmware_version if self.device else None,
            "created_at": iso_utc(self.created_at),
            "updated_at": iso_utc(self.updated_at),
        }
        if last_location is not None:
            data["last_location"] = last_location
        if active_trip is not None:
            data["active_trip"] = active_trip
        if include_relations:
            data["assigned_driver_ids"] = [
                a.driver_id for a in self.assignments.filter_by(is_active=True).all()
            ]
        return data
