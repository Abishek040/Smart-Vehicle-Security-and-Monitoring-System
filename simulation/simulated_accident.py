"""Synthetic MPU6500 telemetry and suspected-impact generator."""

from __future__ import annotations
import math
import random


def generate_normal_mpu6500_sample() -> dict:
    """Normal upright riding vibration readings (g and deg/s)."""
    ax = round(random.gauss(0.02, 0.08), 3)
    ay = round(random.gauss(0.01, 0.08), 3)
    az = round(random.gauss(1.00, 0.09), 3)
    gx = round(random.gauss(0.0, 4.5), 2)
    gy = round(random.gauss(0.0, 4.0), 2)
    gz = round(random.gauss(0.0, 5.0), 2)
    return {
        "accel_x": ax,
        "accel_y": ay,
        "accel_z": az,
        "gyro_x": gx,
        "gyro_y": gy,
        "gyro_z": gz,
        "acceleration_magnitude": round(math.sqrt(ax * ax + ay * ay + az * az), 3),
        "gyroscope_magnitude": round(math.sqrt(gx * gx + gy * gy + gz * gz), 2),
    }


def generate_suspected_impact_sample(manual: bool = False) -> dict:
    """High-acceleration and angular-rate spike simulating a suspected impact."""
    if manual:
        ax, ay, az = 3.20, -1.85, 2.10
        gx, gy, gz = 145.0, -210.0, 95.0
    else:
        ax = round(random.choice([-1, 1]) * random.uniform(2.6, 4.4), 3)
        ay = round(random.choice([-1, 1]) * random.uniform(1.8, 3.2), 3)
        az = round(random.uniform(0.3, 2.5), 3)
        gx = round(random.choice([-1, 1]) * random.uniform(120.0, 290.0), 2)
        gy = round(random.choice([-1, 1]) * random.uniform(100.0, 260.0), 2)
        gz = round(random.choice([-1, 1]) * random.uniform(50.0, 180.0), 2)

    return {
        "accel_x": ax,
        "accel_y": ay,
        "accel_z": az,
        "gyro_x": gx,
        "gyro_y": gy,
        "gyro_z": gz,
        "acceleration_magnitude": round(math.sqrt(ax * ax + ay * ay + az * az), 3),
        "gyroscope_magnitude": round(math.sqrt(gx * gx + gy * gy + gz * gz), 2),
        "event_type": "MANUAL_SIMULATION" if manual else "SUSPECTED_IMPACT",
    }
