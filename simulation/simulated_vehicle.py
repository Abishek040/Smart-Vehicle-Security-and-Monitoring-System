"""Interactive/CLI simulator acting as a virtual Raspberry Pi Pico 2 W.

Exercises the exact same authenticated REST API endpoints as the real firmware:
heartbeat -> fingerprint auth -> GPS streaming -> MPU6500 telemetry ->
suspected impact event -> trip completion.

Usage:
    python simulation/simulated_vehicle.py --url http://127.0.0.1:5000 \
        --device-id PICO-BIKE-001 --token svs_demo_token_bike_001_change_me \
        --fingerprint-id 1 --steps 5 --impact
"""

from __future__ import annotations
import argparse
import sys
import time
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from simulation.simulated_gps import SimulatedGpsStream
from simulation.simulated_accident import (
    generate_normal_mpu6500_sample,
    generate_suspected_impact_sample,
)


def run_simulation(
    base_url: str,
    device_id: str,
    vehicle_id: str,
    token: str,
    fingerprint_id: int,
    steps: int = 5,
    trigger_impact: bool = False,
    gps_offline: bool = False,
    interval: float = 2.0,
) -> None:
    headers = {
        "Content-Type": "application/json",
        "X-Device-ID": device_id,
        "X-Device-Token": token,
    }
    base = base_url.rstrip("/")
    gps_stream = SimulatedGpsStream()

    print(f"[SIM] Sending heartbeat for {device_id} ({vehicle_id})...")
    r = requests.post(
        f"{base}/api/device/heartbeat",
        headers=headers,
        json={"firmware_version": "1.0.0-sim", "rssi_dbm": -54},
        timeout=10,
    )
    print(f"[SIM] Heartbeat HTTP {r.status_code}: {r.json()}")

    print(f"[SIM] Authenticating fingerprint ID #{fingerprint_id}...")
    auth_resp = requests.post(
        f"{base}/api/device/authentication",
        headers=headers,
        json={"vehicle_id": vehicle_id, "fingerprint_id": fingerprint_id, "create_trip": True},
        timeout=10,
    )
    auth_data = auth_resp.json()
    print(f"[SIM] Auth HTTP {auth_resp.status_code}: {auth_data.get('code')} — {auth_data.get('reason')}")
    if not auth_data.get("authorised"):
        print(f"[SIM] LCD: {auth_data.get('lcd_line1')} / {auth_data.get('lcd_line2')}")
        return

    session_id = auth_data.get("session_id")
    print(f"[SIM] Trip started: {session_id} (simulated lock = UNLOCKED)")

    for step in range(1, steps + 1):
        fix = gps_stream.next_fix(fix_available=not gps_offline)
        gps_r = requests.post(
            f"{base}/api/device/gps",
            headers=headers,
            json={"vehicle_id": vehicle_id, "session_id": session_id, **fix},
            timeout=10,
        )
        print(f"[SIM] GPS step {step}/{steps}: HTTP {gps_r.status_code} lat={fix['latitude']} lon={fix['longitude']}")

        imu = generate_normal_mpu6500_sample()
        requests.post(
            f"{base}/api/device/sensor-data",
            headers=headers,
            json={"vehicle_id": vehicle_id, "session_id": session_id, **imu},
            timeout=10,
        )
        time.sleep(interval)

    if trigger_impact:
        impact = generate_suspected_impact_sample(manual=True)
        last_fix = gps_stream.next_fix(fix_available=not gps_offline)
        payload = {
            "vehicle_id": vehicle_id,
            "session_id": session_id,
            "confirmed": True,
            **impact,
            "latitude": last_fix["latitude"],
            "longitude": last_fix["longitude"],
            "notes": "Simulated suspected impact from virtual Pico 2 W CLI.",
        }
        ev_r = requests.post(
            f"{base}/api/device/accident-event",
            headers=headers,
            json=payload,
            timeout=10,
        )
        print(f"[SIM] Suspected Impact HTTP {ev_r.status_code}: {ev_r.json()}")

    end_r = requests.post(
        f"{base}/api/device/trip/end",
        headers=headers,
        json={"vehicle_id": vehicle_id, "session_id": session_id},
        timeout=10,
    )
    print(f"[SIM] Trip end HTTP {end_r.status_code}: {end_r.json().get('lcd_line2')}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate a Pico 2 W vehicle controller against Flask API")
    parser.add_argument("--url", default="http://127.0.0.1:5000", help="Backend base URL")
    parser.add_argument("--device-id", default="PICO-BIKE-001")
    parser.add_argument("--vehicle-id", default="BIKE-001")
    parser.add_argument("--token", default="svs_demo_token_bike_001_change_me")
    parser.add_argument("--fingerprint-id", type=int, default=1)
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--impact", action="store_true", help="Send a simulated suspected impact event")
    parser.add_argument("--gps-offline", action="store_true", help="Simulate GPS unavailable (0,0)")
    parser.add_argument("--interval", type=float, default=1.0)
    args = parser.parse_args()

    run_simulation(
        base_url=args.url,
        device_id=args.device_id,
        vehicle_id=args.vehicle_id,
        token=args.token,
        fingerprint_id=args.fingerprint_id,
        steps=args.steps,
        trigger_impact=args.impact,
        gps_offline=args.gps_offline,
        interval=args.interval,
    )


if __name__ == "__main__":
    main()
