"""Initialise SQLite/SQLAlchemy database tables and optionally seed demo data."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app import create_app
from backend.database.init_db import init_database
from simulation.demo_data import seed_demo_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialise database schema")
    parser.add_argument(
        "--seed-demo",
        action="store_true",
        help="Populate demo vehicles (BIKE-001/002/003), drivers, trips, GPS, and events",
    )
    args = parser.parse_args()

    app = create_app()
    init_database(app)
    print("[OK] Database tables and default settings initialised.")

    if args.seed_demo:
        counts = seed_demo_data(app)
        print(f"[OK] Demo data ready: {counts}")
        print("[NOTE] Demo device tokens are defined in simulation/demo_data.py for local testing only.")


if __name__ == "__main__":
    main()
