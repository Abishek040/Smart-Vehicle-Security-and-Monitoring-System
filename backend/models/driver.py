"""Driver, FingerprintMapping, and DriverVehicleAssignment models."""

from datetime import date
from backend.extensions import db
from backend.utils.validators import iso_utc, utc_now


class Driver(db.Model):
    __tablename__ = "drivers"

    driver_id = db.Column(db.String(40), primary_key=True)
    full_name = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(24), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    licence_number = db.Column(db.String(64), nullable=False, unique=True, index=True)
    licence_category = db.Column(db.String(32), nullable=False, default="MCWG")
    licence_expiry_date = db.Column(db.Date, nullable=False)
    licence_status = db.Column(
        db.String(20), nullable=False, default="ACTIVE"
    )  # ACTIVE | SUSPENDED | REVOKED | EXPIRED
    last_licence_validation_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    fingerprint_mappings = db.relationship(
        "FingerprintMapping",
        backref="driver",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    assignments = db.relationship(
        "DriverVehicleAssignment",
        backref="driver",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    trips = db.relationship("Trip", backref="driver", lazy="dynamic")

    def effective_licence_status(self, today: date | None = None) -> str:
        """Compute live licence validity against current date (stored records only)."""
        ref = today or date.today()
        if self.licence_status in {"SUSPENDED", "REVOKED"}:
            return self.licence_status
        if self.licence_expiry_date < ref:
            return "EXPIRED"
        return "VALID"

    def to_dict(self, include_mappings: bool = True) -> dict:
        eff_status = self.effective_licence_status()
        data = {
            "driver_id": self.driver_id,
            "full_name": self.full_name,
            "phone": self.phone,
            "email": self.email or "",
            "licence_number": self.licence_number,
            "licence_category": self.licence_category,
            "licence_expiry_date": self.licence_expiry_date.isoformat(),
            "licence_status": self.licence_status,
            "effective_licence_status": eff_status,
            "is_licence_valid": eff_status == "VALID",
            "last_licence_validation_at": iso_utc(self.last_licence_validation_at),
            "is_active": self.is_active,
            "assigned_vehicle_ids": [
                a.vehicle_id for a in self.assignments.filter_by(is_active=True).all()
            ],
            "created_at": iso_utc(self.created_at),
            "updated_at": iso_utc(self.updated_at),
        }
        if include_mappings:
            mappings = [m.to_dict() for m in self.fingerprint_mappings.all()]
            data["fingerprint_mappings"] = mappings
            if any(m["enrolment_status"] == "ENROLLED" for m in mappings):
                data["fingerprint_status"] = "ENROLLED"
            elif any(m["enrolment_status"] == "PENDING" for m in mappings):
                data["fingerprint_status"] = "PENDING"
            else:
                data["fingerprint_status"] = "NOT_ENROLLED"
        return data


class DriverVehicleAssignment(db.Model):
    __tablename__ = "driver_vehicle_assignments"
    __table_args__ = (
        db.UniqueConstraint("driver_id", "vehicle_id", name="uq_driver_vehicle"),
    )

    id = db.Column(db.Integer, primary_key=True)
    driver_id = db.Column(
        db.String(40),
        db.ForeignKey("drivers.driver_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    assigned_at = db.Column(db.DateTime, nullable=False, default=utc_now)


class FingerprintMapping(db.Model):
    """Maps a local R307 template ID to a driver and vehicle. No biometric data stored."""

    __tablename__ = "fingerprint_mappings"
    __table_args__ = (
        db.UniqueConstraint(
            "vehicle_id", "fingerprint_id", name="uq_vehicle_fingerprint_slot"
        ),
    )

    mapping_id = db.Column(db.String(48), primary_key=True)
    driver_id = db.Column(
        db.String(40),
        db.ForeignKey("drivers.driver_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vehicle_id = db.Column(
        db.String(40),
        db.ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fingerprint_id = db.Column(db.Integer, nullable=True, index=True)  # R307 slot 0..1000
    enrolment_status = db.Column(
        db.String(20), nullable=False, default="PENDING"
    )  # PENDING | ENROLLED | FAILED | REVOKED
    enrolment_mode = db.Column(
        db.String(20), nullable=False, default="REMOTE"
    )  # REMOTE | MANUAL_LOCAL | SIMULATION
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    def to_dict(self) -> dict:
        return {
            "mapping_id": self.mapping_id,
            "driver_id": self.driver_id,
            "vehicle_id": self.vehicle_id,
            "fingerprint_id": self.fingerprint_id,
            "enrolment_status": self.enrolment_status,
            "enrolment_mode": self.enrolment_mode,
            "created_at": iso_utc(self.created_at),
            "updated_at": iso_utc(self.updated_at),
        }
