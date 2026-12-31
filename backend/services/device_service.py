"""Device registration, heartbeat, token management, and command queue service."""

import json
import uuid
from backend.extensions import db
from backend.models.device import Device, DeviceCommand
from backend.utils.security import generate_device_token, hash_device_token
from backend.utils.validators import safe_int, utc_now


def register_or_get_device(
    device_id: str,
    vehicle_id: str | None = None,
    firmware_version: str = "1.0.0",
    fixed_token: str | None = None,
) -> tuple[Device, str]:
    """Create a new device controller record and return (device, plaintext_token)."""
    raw_token = fixed_token or generate_device_token()
    device = Device(
        device_id=device_id,
        vehicle_id=vehicle_id,
        api_token_hash=hash_device_token(raw_token),
        token_hint=raw_token[-6:],
        device_status="OFFLINE",
        is_active=True,
        firmware_version=firmware_version,
    )
    db.session.add(device)
    db.session.commit()
    return device, raw_token


def rotate_device_token(device: Device) -> str:
    """Issue a new API token for an existing device and store only its hash."""
    raw_token = generate_device_token()
    device.api_token_hash = hash_device_token(raw_token)
    device.token_hint = raw_token[-6:]
    device.updated_at = utc_now()
    db.session.commit()
    return raw_token


def record_heartbeat(
    device: Device,
    firmware_version: str | None = None,
    ip_address: str | None = None,
    rssi_dbm=None,
) -> Device:
    """Update device heartbeat timestamp and online state."""
    now = utc_now()
    device.last_seen = now
    device.device_status = "ONLINE"
    if firmware_version:
        device.firmware_version = str(firmware_version)[:32]
    if ip_address:
        device.ip_address = str(ip_address)[:64]
    rssi = safe_int(rssi_dbm)
    if rssi is not None:
        device.rssi_dbm = rssi
    db.session.commit()
    return device


def enqueue_command(
    device_id: str,
    command_type: str,
    payload: dict | None = None,
) -> DeviceCommand:
    """Queue a remote command for the target Pico 2 W controller to poll."""
    cmd = DeviceCommand(
        command_id=f"CMD-{uuid.uuid4().hex[:10].upper()}",
        device_id=device_id,
        command_type=command_type.upper(),
        command_payload=json.dumps(payload or {}),
        command_status="PENDING",
    )
    db.session.add(cmd)
    db.session.commit()
    return cmd


def fetch_pending_commands(device_id: str) -> list[DeviceCommand]:
    """Return pending commands for a device and mark them SENT."""
    commands = (
        DeviceCommand.query.filter_by(device_id=device_id, command_status="PENDING")
        .order_by(DeviceCommand.created_at.asc())
        .all()
    )
    for cmd in commands:
        cmd.command_status = "SENT"
    if commands:
        db.session.commit()
    return commands


def acknowledge_command(
    command: DeviceCommand,
    status: str,
    result_message: str | None = None,
) -> DeviceCommand:
    """Acknowledge completion/failure of a device command."""
    normalized = status.strip().upper()
    if normalized not in {"COMPLETED", "FAILED", "CANCELLED"}:
        normalized = "COMPLETED"
    command.command_status = normalized
    command.result_message = result_message
    command.acknowledged_at = utc_now()
    db.session.commit()
    return command
