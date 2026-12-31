"""Input validation helpers for API payloads and GPS coordinates."""

from datetime import date, datetime, timezone
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9\-\s]{7,20}$")
ID_RE = re.compile(r"^[A-Za-z0-9_\-]{2,40}$")

# Motorcycle-compatible driving licence categories (India / international demo labels)
MOTORCYCLE_LICENCE_CATEGORIES = {
    "MCWG",
    "MCWOG",
    "2W",
    "MOTORCYCLE",
    "A",
    "A1",
    "A2",
    "AM",
    "LMV+MCWG",
}


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime compatible with SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso_utc(dt: datetime | None) -> str | None:
    """Format a naive or aware UTC datetime as ISO-8601 string with Z suffix."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt.isoformat() + "Z"


def parse_iso_date(value: str | None) -> date | None:
    """Parse YYYY-MM-DD date string safely."""
    if not value:
        return None
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Parse ISO-8601 timestamp into naive UTC datetime."""
    if not value:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is not None:
            parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
        return parsed
    except ValueError:
        return None


def is_valid_id(value: str | None) -> bool:
    return bool(value and ID_RE.match(str(value).strip()))


def is_valid_email(value: str | None) -> bool:
    if not value:
        return True  # optional field
    return bool(EMAIL_RE.match(str(value).strip()))


def is_valid_phone(value: str | None) -> bool:
    if not value:
        return False
    return bool(PHONE_RE.match(str(value).strip()))


def is_valid_gps_coordinates(lat, lon) -> bool:
    """Validate GPS lat/lon and strictly reject null, NaN, out-of-range, or (0, 0)."""
    try:
        if lat is None or lon is None:
            return False
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False

    if lat_f != lat_f or lon_f != lon_f:  # NaN check
        return False
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        return False
    # Reject null-island / uninitialized GPS zero readings
    if abs(lat_f) < 1e-6 and abs(lon_f) < 1e-6:
        return False
    return True


def is_licence_category_allowed(
    licence_category: str | None, vehicle_type: str | None = "MOTORCYCLE"
) -> bool:
    """Check whether stored licence category permits the requested vehicle type."""
    if not licence_category:
        return False
    cat = licence_category.strip().upper().replace(" ", "")
    vtype = (vehicle_type or "MOTORCYCLE").strip().upper()

    # Support comma/plus separated categories such as "LMV, MCWG"
    tokens = {tok.strip() for tok in re.split(r"[,+/]", cat) if tok.strip()}

    if vtype in {"MOTORCYCLE", "BIKE", "TWO_WHEELER", "SCOOTER"}:
        return cat in MOTORCYCLE_LICENCE_CATEGORIES or bool(
            tokens & MOTORCYCLE_LICENCE_CATEGORIES
        )
    if vtype in {"CAR", "LMV", "FOUR_WHEELER"}:
        return bool(tokens & {"LMV", "B", "CAR", "HMV"})
    return False  # unknown vehicle type: fail closed


def safe_float(value, default: float | None = None) -> float | None:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default: int | None = None) -> int | None:
    try:
        if value is None or value == "":
            return default
        return int(value)
    except (TypeError, ValueError):
        return default
