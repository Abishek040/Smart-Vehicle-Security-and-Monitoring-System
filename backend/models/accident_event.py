"""Suspected impact / accident event model."""

from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class AccidentEvent(db.Model):
    """Records suspected impact events from MPU6500 or manual demo button."""

    __tablename__ = "accident_events"

    event_id = db.Column(db.String(48), primary_key=True)
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    driver_id = db.Column(
        db.String(40),
        db.ForeignKey("drivers.driver_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    session_id = db.Column(
        db.String(48),
        db.ForeignKey("trips.session_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_time = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    gps_valid = db.Column(db.Boolean, nullable=False, default=False)

    accel_x = db.Column(db.Float, nullable=True)
    accel_y = db.Column(db.Float, nullable=True)
    accel_z = db.Column(db.Float, nullable=True)
    gyro_x = db.Column(db.Float, nullable=True)
    gyro_y = db.Column(db.Float, nullable=True)
    gyro_z = db.Column(db.Float, nullable=True)
    acceleration_magnitude = db.Column(db.Float, nullable=False, default=0.0)
    gyroscope_magnitude = db.Column(db.Float, nullable=False, default=0.0)

    event_type = db.Column(
        db.String(40), nullable=False, default="SUSPECTED_IMPACT"
    )  # SUSPECTED_IMPACT | MANUAL_SIMULATION
    event_status = db.Column(
        db.String(32), nullable=False, default="DETECTED", index=True
    )  # DETECTED | PENDING_CONFIRMATION | CONFIRMED | CANCELLED | NOTIFICATION_SENT | NOTIFICATION_FAILED
    confirmation_status = db.Column(
        db.String(32), nullable=False, default="PENDING_CONFIRMATION"
    )  # PENDING_CONFIRMATION | CONFIRMED | CANCELLED
    notes = db.Column(db.Text, nullable=True)
    dedup_key = db.Column(db.String(100), nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    driver = db.relationship("Driver", lazy="joined")
    notifications = db.relationship(
        "Notification", backref="accident_event", lazy="dynamic"
    )

    def to_dict(self) -> dict:
        notif_statuses = [n.notification_status for n in self.notifications.all()]
        latest_notif_status = notif_statuses[-1] if notif_statuses else "NONE"
        return {
            "event_id": self.event_id,
            "vehicle_id": self.vehicle_id,
            "vehicle_name": self.vehicle.vehicle_name if self.vehicle else self.vehicle_id,
            "driver_id": self.driver_id,
            "driver_name": self.driver.full_name if self.driver else "Unassigned / Unknown",
            "session_id": self.session_id,
            "event_time": iso_utc(self.event_time),
            "latitude": round(self.latitude, 6) if self.latitude is not None else None,
            "longitude": round(self.longitude, 6) if self.longitude is not None else None,
            "gps_valid": self.gps_valid,
            "accel_x": self.accel_x,
            "accel_y": self.accel_y,
            "accel_z": self.accel_z,
            "gyro_x": self.gyro_x,
            "gyro_y": self.gyro_y,
            "gyro_z": self.gyro_z,
            "acceleration_magnitude": round(self.acceleration_magnitude, 3),
            "gyroscope_magnitude": round(self.gyroscope_magnitude, 2),
            "event_type": self.event_type,
            "event_status": self.event_status,
            "confirmation_status": self.confirmation_status,
            "notification_status": latest_notif_status,
            "notes": self.notes or "",
            "created_at": iso_utc(self.created_at),
        }
