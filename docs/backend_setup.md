# Backend Setup Guide

## Local Development (Windows & Linux)
1. Run `python scripts/setup_environment.py` to create `.env` with a strong random `SECRET_KEY`.
2. Run `python scripts/initialise_database.py --seed-demo` to create SQLite tables and optional demo records (`BIKE-001`, `BIKE-002`, `BIKE-003`).
3. Run `python scripts/create_admin.py` to create your owner username and hashed password.
4. Start the server: `python scripts/run_development.py`.

For Pico 2 W testing over local Wi-Fi, set `FLASK_HOST=0.0.0.0` in `.env` and allow TCP port `5000` through your local firewall.

## Production Deployment Notes
- Serve behind **HTTPS** (e.g. Nginx / Cloudflare Tunnel / Render / Railway).
- Set `SESSION_COOKIE_SECURE=1` and `FLASK_DEBUG=0`.
- Run using Gunicorn: `gunicorn "backend.app:app" --bind 0.0.0.0:8000 --workers 2`.
- Keep `DATABASE_URL` pointing to managed PostgreSQL or persistent storage, and optionally enable Firebase Realtime Database mirroring (`cloud/deployment_guide.md`).
