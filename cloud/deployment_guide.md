# Cloud Deployment Guide (Firebase Realtime Database + Flask Backend)

## Architecture Principle

The Raspberry Pi Pico 2 W and the owner web dashboard **never** talk directly to Firebase with embedded admin keys.

```text
Pico 2 W  --(HTTPS + X-Device-Token)-->  Flask REST API  --(Service Account)-->  Firebase RTDB
Browser   --(HTTPS Session Cookie)---->  Flask REST API  <---------------------- SQLite / Firebase
```

## 1. Create a Free Firebase Project

1. Go to the [Firebase Console](https://console.firebase.google.com/).
2. Create a new project (e.g. `smart-vehicle-demo`).
3. Under **Build → Realtime Database**, create a database in **Locked Mode** (start with `.read: false, .write: false`).
4. Apply the rules from `cloud/database_rules.example.json`.
5. Note your database URL (e.g. `https://smart-vehicle-demo-default-rtdb.asia-southeast1.firebasedatabase.app`).

## 2. Generate a Service Account Key

1. Open **Project Settings → Service Accounts**.
2. Click **Generate new private key** and save the JSON file as:
   `cloud/firebase_config.json` (this path is already listed in `.gitignore`).
3. Uncomment `firebase-admin==6.6.0` in `requirements.txt` and run:
   ```bash
   pip install firebase-admin==6.6.0
   ```

## 3. Configure `.env`

```env
FIREBASE_ENABLED=1
FIREBASE_DATABASE_URL=https://YOUR-PROJECT-default-rtdb.firebaseio.com
FIREBASE_SERVICE_ACCOUNT_PATH=cloud/firebase_config.json
FIREBASE_ROOT_PATH=smart_vehicle_system
```

## 4. Hosting the Flask Backend Free / Low-Cost

You can host the Flask API using any Python WSGI host (e.g. Render free tier, Railway, Fly.io, or a local VM behind Cloudflare Tunnel / Tailscale Funnel) with HTTPS enabled:

```bash
gunicorn "backend.app:app" --bind 0.0.0.0:8000 --workers 2
```

Set `SESSION_COOKIE_SECURE=1` and a strong random `SECRET_KEY` when serving over HTTPS.

> **Free-tier Note:** Local SQLite mode requires zero cloud account setup and is ideal for college lab demos and unit testing. Enable Firebase when demonstrating cloud database persistence.
