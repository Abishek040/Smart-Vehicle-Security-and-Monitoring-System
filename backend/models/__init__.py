"""SQLAlchemy models package for Smart Vehicle Security & Monitoring System."""

from backend.models.user import User
from backend.models.vehicle import Vehicle
from backend.models.device import Device, DeviceCommand
from backend.models.driver import Driver, FingerprintMapping, DriverVehicleAssignment
from backend.models.trip import Trip, AuthenticationAttempt
from backend.models.location import GpsLocation, SensorTelemetry
from backend.models.accident_event import AccidentEvent
from backend.models.notification import Notification, SystemSetting

__all__ = [
    "User",
    "Vehicle",
    "Device",
    "DeviceCommand",
    "Driver",
    "FingerprintMapping",
    "DriverVehicleAssignment",
    "Trip",
    "AuthenticationAttempt",
    "GpsLocation",
    "SensorTelemetry",
    "AccidentEvent",
    "Notification",
    "SystemSetting",
]
