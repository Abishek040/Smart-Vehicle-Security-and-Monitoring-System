"""Authentication, token hashing, and access-control decorators."""

import hashlib
import hmac
import secrets
from functools import wraps
from typing import Callable

from flask import g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(plain_password: str) -> str:
    """Hash an owner account password using Werkzeug PBKDF2/scrypt."""
    return generate_password_hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify an owner password against its stored hash."""
    if not password_hash or not plain_password:
        return False
    return check_password_hash(password_hash, plain_password)


def generate_device_token() -> str:
    """Generate a cryptographically random URL-safe device API token."""
    return f"svs_{secrets.token_urlsafe(32)}"


def hash_device_token(raw_token: str) -> str:
    """Compute a SHA-256 hex digest of a device API token for safe storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_device_token(stored_hash: str, provided_token: str) -> bool:
    """Constant-time verification of a device API token."""
    if not stored_hash or not provided_token:
        return False
    candidate = hash_device_token(provided_token)
    return hmac.compare_digest(stored_hash, candidate)


def extract_device_credentials() -> tuple[str | None, str | None]:
    """Read device_id and bearer/API token from headers (or JSON fallback for ID)."""
    device_id = request.headers.get("X-Device-ID", "").strip()
    token = request.headers.get("X-Device-Token", "").strip()

    if not token:
        auth_header = request.headers.get("Authorization", "").strip()
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

    if not device_id and request.is_json:
        payload = request.get_json(silent=True) or {}
        device_id = str(payload.get("device_id", "")).strip()

    return (device_id or None, token or None)


def login_required_page(view: Callable) -> Callable:
    """Protect HTML dashboard views by redirecting unauthenticated users to login."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("auth.login_page", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def login_required_api(view: Callable) -> Callable:
    """Protect owner JSON API endpoints with HTTP 401 when not logged in."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            return (
                jsonify({"ok": False, "error": "Authentication required. Please sign in."}),
                401,
            )
        return view(*args, **kwargs)

    return wrapped


def device_auth_required(view: Callable) -> Callable:
    """Authenticate a Raspberry Pi Pico 2 W device controller via API token."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        from backend.models.device import Device

        device_id, raw_token = extract_device_credentials()
        if not device_id or not raw_token:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Missing device credentials. Provide X-Device-ID and X-Device-Token headers.",
                    }
                ),
                401,
            )

        device = Device.query.filter_by(device_id=device_id).first()
        if not device or not device.is_active:
            return jsonify({"ok": False, "error": "Unknown or deactivated device."}), 401

        if not verify_device_token(device.api_token_hash, raw_token):
            return jsonify({"ok": False, "error": "Invalid device authentication token."}), 401

        g.authenticated_device = device
        return view(*args, **kwargs)

    return wrapped


def get_current_user():
    """Return the signed-in User model instance or None."""
    from backend.models.user import User

    user_id = session.get("user_id")
    if not user_id:
        return None
    return db_get_user(User, user_id)


def db_get_user(model, user_id):
    from backend.extensions import db

    return db.session.get(model, user_id)
