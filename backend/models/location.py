"""GPS location history and MPU6500 telemetry models."""

from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class GpsLocation(db.Model):
    __tablename__ = "gps_locations"
    __table_args__ = (
        db.Index("ix_gps_vehicle_recorded", "vehicle_id", "recorded_at"),
    )

    location_id = db.Column(db.String(48), primary_key=True)
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_id = db.Column(
        db.String(48),
        db.ForeignKey("trips.session_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    speed = db.Column(db.Float, nullable=True)  # km/h
    gps_fix = db.Column(db.Boolean, nullable=False, default=True)
    satellites = db.Column(db.Integer, nullable=True)
    gps_timestamp = db.Column(db.DateTime, nullable=True)
    recorded_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    def to_dict(self) -> dict:
        return {
            "location_id": self.location_id,
            "vehicle_id": self.vehicle_id,
            "session_id": self.session_id,
            "latitude": round(self.latitude, 6),
            "longitude": round(self.longitude, 6),
            "speed": round(self.speed, 2) if self.speed is not None else None,
            "gps_fix": self.gps_fix,
            "satellites": self.satellites,
            "gps_timestamp": iso_utc(self.gps_timestamp),
            "recorded_at": iso_utc(self.recorded_at),
        }


class SensorTelemetry(db.Model):
    """Stores sampled MPU6500 readings for monitoring and diagnostics."""

    __tablename__ = "sensor_telemetry"

    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    session_id = db.Column(db.String(48), nullable=True)
    accel_x = db.Column(db.Float, nullable=False, default=0.0)
    accel_y = db.Column(db.Float, nullable=False, default=0.0)
    accel_z = db.Column(db.Float, nullable=False, default=1.0)
    gyro_x = db.Column(db.Float, nullable=False, default=0.0)
    gyro_y = db.Column(db.Float, nullable=False, default=0.0)
    gyro_z = db.Column(db.Float, nullable=False, default=0.0)
    accel_magnitude = db.Column(db.Float, nullable=False, default=1.0)
    gyro_magnitude = db.Column(db.Float, nullable=False, default=0.0)
    recorded_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "session_id": self.session_id,
            "accel_x": round(self.accel_x, 3),
            "accel_y": round(self.accel_y, 3),
            "accel_z": round(self.accel_z, 3),
            "gyro_x": round(self.gyro_x, 2),
            "gyro_y": round(self.gyro_y, 2),
            "gyro_z": round(self.gyro_z, 2),
            "accel_magnitude": round(self.accel_magnitude, 3),
            "gyro_magnitude": round(self.gyro_magnitude, 2),
            "recorded_at": iso_utc(self.recorded_at),
        }
