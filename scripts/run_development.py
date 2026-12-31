"""Run the Flask development server locally."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.app import create_app


def main() -> None:
    app = create_app()
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "0") == "1"
    print(f"[START] Smart Vehicle Dashboard running at http://{host}:{port}")
    print(f"[MODE]  SYSTEM_MODE={app.config['SYSTEM_MODE']} | SMS_PROVIDER={app.config['SMS_PROVIDER']}")
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    main()
