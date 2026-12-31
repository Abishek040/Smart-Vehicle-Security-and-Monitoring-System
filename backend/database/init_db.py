"""Database initialization and default settings seeding."""

from backend.extensions import db
from backend.models import SystemSetting, User
from backend.utils.security import hash_password


DEFAULT_SETTINGS = [
    (
        "owner_phone_number",
        "+910000000000",
        "Recipient phone number for suspected impact SMS notifications",
    ),
    (
        "heartbeat_timeout_seconds",
        "45",
        "Seconds without a device heartbeat before marking vehicle OFFLINE",
    ),
    (
        "gps_reporting_interval_seconds",
        "5",
        "Recommended GPS upload interval from Pico 2 W during active trips",
    ),
    (
        "impact_accel_threshold_g",
        "3.0",
        "MPU6500 acceleration magnitude threshold (g) for suspected impact",
    ),
    (
        "impact_gyro_threshold_dps",
        "250.0",
        "MPU6500 angular velocity threshold (deg/s) for suspected impact",
    ),
    (
        "accident_cooldown_seconds",
        "60",
        "Minimum seconds between consecutive suspected impact events per vehicle",
    ),
    (
        "event_confirmation_window_seconds",
        "15",
        "Seconds allowing local cancel button press before alert escalation",
    ),
]


def init_database(app) -> None:
    """Create all tables and populate non-secret default settings if absent."""
    with app.app_context():
        db.create_all()
        for key, default_val, desc in DEFAULT_SETTINGS:
            if db.session.get(SystemSetting, key) is None:
                db.session.add(
                    SystemSetting(key=key, value=default_val, description=desc)
                )
        db.session.commit()


def ensure_owner_account(
    username: str,
    email: str,
    password: str,
    full_name: str = "Fleet Owner",
) -> User:
    """Create or update an owner account safely without hardcoding credentials."""
    user = User.query.filter_by(username=username).first()
    if user is None:
        user = User(
            username=username,
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role="OWNER",
            is_active=True,
        )
        db.session.add(user)
    else:
        user.email = email
        user.full_name = full_name
        user.password_hash = hash_password(password)
        user.is_active = True
    db.session.commit()
    return user
