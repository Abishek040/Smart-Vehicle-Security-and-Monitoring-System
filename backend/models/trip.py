"""Trip session and authentication audit log models."""

from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class Trip(db.Model):
    __tablename__ = "trips"

    session_id = db.Column(db.String(48), primary_key=True)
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
    start_time = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    end_time = db.Column(db.DateTime, nullable=True)
    auth_result = db.Column(db.String(40), nullable=False, default="AUTHORISED")
    trip_status = db.Column(
        db.String(20), nullable=False, default="ACTIVE", index=True
    )  # ACTIVE | COMPLETED | INTERRUPTED
    start_lat = db.Column(db.Float, nullable=True)
    start_lon = db.Column(db.Float, nullable=True)
    last_lat = db.Column(db.Float, nullable=True)
    last_lon = db.Column(db.Float, nullable=True)

    locations = db.relationship("GpsLocation", backref="trip", lazy="dynamic")
    events = db.relationship("AccidentEvent", backref="trip", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "vehicle_id": self.vehicle_id,
            "vehicle_name": self.vehicle.vehicle_name if self.vehicle else self.vehicle_id,
            "driver_id": self.driver_id,
            "driver_name": self.driver.full_name if self.driver else "Unknown",
            "start_time": iso_utc(self.start_time),
            "end_time": iso_utc(self.end_time),
            "auth_result": self.auth_result,
            "trip_status": self.trip_status,
            "start_lat": self.start_lat,
            "start_lon": self.start_lon,
            "last_lat": self.last_lat,
            "last_lon": self.last_lon,
            "event_count": self.events.count(),
        }


class AuthenticationAttempt(db.Model):
    __tablename__ = "authentication_attempts"

    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    device_id = db.Column(db.String(48), nullable=False)
    driver_id = db.Column(db.String(40), nullable=True)
    fingerprint_id = db.Column(db.Integer, nullable=True)
    result = db.Column(db.String(40), nullable=False, index=True)
    reason = db.Column(db.String(200), nullable=False)
    authorised = db.Column(db.Boolean, nullable=False, default=False)
    attempted_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "device_id": self.device_id,
            "driver_id": self.driver_id,
            "fingerprint_id": self.fingerprint_id,
            "result": self.result,
            "reason": self.reason,
            "authorised": self.authorised,
            "attempted_at": iso_utc(self.attempted_at),
        }
