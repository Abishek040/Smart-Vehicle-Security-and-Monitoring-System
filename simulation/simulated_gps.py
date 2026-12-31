"""Synthetic GPS route generator for Chennai/Coimbatore demo tabletop testing."""

from __future__ import annotations
import math
import random
from datetime import datetime, timezone


# Default route loop around Chennai (Guindy -> Adyar -> Velachery -> Guindy)
DEFAULT_WAYPOINTS = [
    (13.0067, 80.2206),
    (13.0089, 80.2285),
    (13.0063, 80.2371),
    (13.0012, 80.2442),
    (12.9945, 80.2398),
    (12.9890, 80.2312),
    (12.9922, 80.2215),
    (12.9994, 80.2179),
]


class SimulatedGpsStream:
    """Produces realistic NMEA-equivalent GPS coordinates along a route loop."""

    def __init__(self, waypoints: list[tuple[float, float]] | None = None, step_noise: float = 0.00015):
        self.waypoints = waypoints or DEFAULT_WAYPOINTS
        self.index = 0
        self.step_noise = step_noise

    def next_fix(self, fix_available: bool = True) -> dict:
        if not fix_available:
            return {
                "gps_fix": False,
                "latitude": 0.0,
                "longitude": 0.0,
                "speed": 0.0,
                "satellites": 0,
                "gps_timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }

        base_lat, base_lon = self.waypoints[self.index % len(self.waypoints)]
        self.index += 1
        lat = base_lat + random.uniform(-self.step_noise, self.step_noise)
        lon = base_lon + random.uniform(-self.step_noise, self.step_noise)
        speed = round(24.0 + 14.0 * abs(math.sin(self.index * 0.45)), 1)
        return {
            "gps_fix": True,
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "speed": speed,
            "satellites": random.randint(6, 11),
            "gps_timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
