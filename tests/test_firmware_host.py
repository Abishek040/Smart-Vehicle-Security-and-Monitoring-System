"""Host tests for Pico logic (no hardware): MicroPython time calls are stubbed."""

import struct
import sys
import time
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent / "firmware"))


@pytest.fixture(autouse=True)
def ticks(monkeypatch):
    monkeypatch.setattr(time, "ticks_ms", lambda: int(time.monotonic() * 1000), raising=False)
    monkeypatch.setattr(time, "ticks_diff", lambda a, b: a - b, raising=False)
    monkeypatch.setattr(time, "ticks_add", lambda a, b: a + b, raising=False)
    monkeypatch.setattr(time, "sleep_ms", lambda ms: None, raising=False)


class FakeUart:
    def __init__(self, reply):
        self.reply, self.ready = reply, False

    def write(self, _):
        self.ready = True

    def any(self):
        return self.ready

    def read(self):
        self.ready = False
        return self.reply


def _ack(corrupt=False):
    body = bytes([0x07]) + struct.pack(">H", 3) + b"\x00"
    checksum = sum(body) + (1 if corrupt else 0)
    return b"\xEF\x01\xFF\xFF\xFF\xFF" + body + struct.pack(">H", checksum)


@pytest.mark.parametrize("corrupt,expected", [(False, True), (True, False)])
def test_fingerprint_reply_checksum(corrupt, expected):
    from fingerprint import R307Fingerprint

    sensor = R307Fingerprint(timeout_ms=50)
    sensor.uart = FakeUart(_ack(corrupt))
    assert sensor.verify_password() is expected


def test_offline_buffer_keeps_accidents_and_drops_rejected(tmp_path):
    from local_storage import LocalEventBuffer

    buf = LocalEventBuffer(str(tmp_path / "q.jsonl"), max_entries=2)
    buf.append("/api/device/accident-event", {})
    buf.append("/api/device/trip/end", {})
    buf.append("/api/device/trip/end", {})
    assert "accident-event" in buf._read_lines()[0]

    class Api:
        def post(self, endpoint, payload, retry=False):
            assert "age_seconds" in payload
            return False, {"status_code": 400}

    buf.flush(Api())
    assert buf._read_lines() == []


def test_calibration_works_when_mounted_sideways():
    from mpu6500 import MPU6500

    imu = MPU6500(None)
    imu.available = True
    imu.read_raw = lambda: (4200, 0, 0, 0, 0, 0, 0)  # gravity on X
    imu.calibrate(samples=5)
    sample = imu.read()
    assert sample["accel_x"] == pytest.approx(1.0, abs=0.01)
    assert sample["accel_z"] == pytest.approx(0.0, abs=0.01)
