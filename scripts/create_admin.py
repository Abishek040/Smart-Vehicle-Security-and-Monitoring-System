"""Securely create or reset the dashboard owner account."""

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app import create_app
from backend.database.init_db import ensure_owner_account


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update the owner account")
    parser.add_argument("--username", help="Owner username")
    parser.add_argument("--email", help="Owner email")
    parser.add_argument("--full-name", default="Fleet Owner", help="Owner display name")
    parser.add_argument("--password", help="Owner password (omit to prompt securely)")
    args = parser.parse_args()

    username = args.username or input("Owner username [owner]: ").strip() or "owner"
    email = args.email or input("Owner email [owner@example.local]: ").strip() or "owner@example.local"
    password = args.password
    if not password:
        password = getpass.getpass("Owner password (min 8 chars): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("[ERROR] Passwords do not match.")
            sys.exit(1)

    if len(password) < 8:
        print("[ERROR] Password must be at least 8 characters.")
        sys.exit(1)

    app = create_app()
    with app.app_context():
        user = ensure_owner_account(username=username, email=email, password=password, full_name=args.full_name)
        print(f"[OK] Owner account ready: username='{user.username}', email='{user.email}'")


if __name__ == "__main__":
    main()
