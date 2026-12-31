"""Application configuration loaded from environment variables."""

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _default_sqlite_uri() -> str:
    instance_dir = BASE_DIR / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(instance_dir / 'smart_vehicle.db').as_posix()}"


def _resolve_db_uri() -> str:
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        return _default_sqlite_uri()
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        rel_path = raw.replace("sqlite:///", "", 1)
        abs_path = (BASE_DIR / rel_path).resolve()
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{abs_path.as_posix()}"
    return raw


class Config:
    """Base configuration shared across environments."""

    BASE_DIR = BASE_DIR
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-key-change-in-env")
    SYSTEM_MODE = os.getenv("SYSTEM_MODE", "SIMULATION").strip().upper()

    SQLALCHEMY_DATABASE_URI = _resolve_db_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # Connectivity & detection defaults
    HEARTBEAT_TIMEOUT_SECONDS = int(os.getenv("HEARTBEAT_TIMEOUT_SECONDS", "45"))
    GPS_MAX_AGE_SECONDS = int(os.getenv("GPS_MAX_AGE_SECONDS", "120"))
    ACCIDENT_COOLDOWN_SECONDS = int(os.getenv("ACCIDENT_COOLDOWN_SECONDS", "60"))
    DEFAULT_IMPACT_ACCEL_G = float(os.getenv("DEFAULT_IMPACT_ACCEL_G", "3.0"))
    DEFAULT_IMPACT_GYRO_DPS = float(os.getenv("DEFAULT_IMPACT_GYRO_DPS", "250.0"))
    EVENT_CONFIRMATION_WINDOW_SECONDS = int(
        os.getenv("EVENT_CONFIRMATION_WINDOW_SECONDS", "15")
    )

    # SMS Gateway
    SMS_PROVIDER = os.getenv("SMS_PROVIDER", "mock").strip().lower()
    SMS_API_KEY = os.getenv("SMS_API_KEY", "").strip()
    SMS_DEVICE_ID = os.getenv("SMS_DEVICE_ID", "").strip()
    OWNER_PHONE_NUMBER = os.getenv("OWNER_PHONE_NUMBER", "+910000000000").strip()
    FAST2SMS_ROUTE = os.getenv("FAST2SMS_ROUTE", "q").strip()
    FAST2SMS_SENDER_ID = os.getenv("FAST2SMS_SENDER_ID", "TXTIND").strip()
    TEXTBEE_BASE_URL = os.getenv(
        "TEXTBEE_BASE_URL", "https://api.textbee.dev/api/v1"
    ).strip()

    # Firebase Realtime Database optional cloud mirror
    FIREBASE_ENABLED = _as_bool(os.getenv("FIREBASE_ENABLED"), False)
    FIREBASE_DATABASE_URL = os.getenv("FIREBASE_DATABASE_URL", "").strip()
    FIREBASE_SERVICE_ACCOUNT_PATH = os.getenv(
        "FIREBASE_SERVICE_ACCOUNT_PATH", "cloud/firebase_config.json"
    ).strip()
    FIREBASE_ROOT_PATH = os.getenv(
        "FIREBASE_ROOT_PATH", "smart_vehicle_system"
    ).strip()

    # Rate Limiting
    RATELIMIT_ENABLED = _as_bool(os.getenv("RATE_LIMIT_ENABLED"), True)
    RATELIMIT_STORAGE_URI = os.getenv("RATE_LIMIT_STORAGE_URI", "memory://").strip()
    RATELIMIT_DEFAULT = "300 per minute"


class TestingConfig(Config):
    """Isolated in-memory configuration for pytest."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    SESSION_COOKIE_SECURE = False
    SMS_PROVIDER = "mock"
    FIREBASE_ENABLED = False
    SYSTEM_MODE = "SIMULATION"
    SECRET_KEY = "test-secret-key-not-for-production"
    HEARTBEAT_TIMEOUT_SECONDS = 30
    ACCIDENT_COOLDOWN_SECONDS = 60
