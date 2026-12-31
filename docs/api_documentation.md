# REST API Documentation

All API responses return JSON with an `ok` boolean.

## Authentication Schemes
1. **Owner Session Cookie** — Obtained via `POST /login` or `POST /api/auth/login` (used by the web dashboard).
2. **Device Token Headers** — Required on all `/api/device/*` telemetry/auth endpoints (except owner-only `/api/device/register`):
   - `X-Device-ID: PICO-BIKE-001`
   - `X-Device-Token: svs_...` (or `Authorization: Bearer svs_...`)

## Device Endpoints (Pico 2 W)

| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/device/register` | Owner | Register a new controller & receive one-time API token |
| `POST` | `/api/device/heartbeat` | Device | Update `last_seen`, firmware version, and Wi-Fi RSSI |
| `POST` | `/api/device/authentication` | Device | Verify numeric `fingerprint_id` + stored licence; fail-closed |
| `POST` | `/api/device/trip/end` | Device | Complete active trip and return simulated lock to `LOCKED` |
| `POST` | `/api/device/gps` | Device | Ingest valid GPS fix (rejects `0,0` & `gps_fix=false` with HTTP 400) |
| `POST` | `/api/device/sensor-data` | Device | Log MPU6500 calibrated readings |
| `POST` | `/api/device/accident-event` | Device | Record suspected impact (cooldown & `dedup_key` guarded) |
| `POST` | `/api/device/accident-event/<id>/confirm` | Device | Confirm or cancel pending event from physical buttons |
| `GET` | `/api/device/commands` | Device | Poll queued remote commands (`PING`, `ENROL_FINGERPRINT`, etc.) |
| `POST` | `/api/device/command-ack` | Device | Acknowledge command completion and save enrolled slot ID |

## Owner Dashboard Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Unauthenticated health check & active mode |
| `GET` | `/api/dashboard/summary` | Summary cards, recent auth, events, locations, activity |
| `GET/POST` | `/api/vehicles` | List (filtered) or create vehicles |
| `GET/PUT/DELETE` | `/api/vehicles/<vehicle_id>` | Detail view, edit, or deactivate vehicle |
| `GET` | `/api/vehicles/<vehicle_id>/location` | Latest valid fix + recent track polyline |
| `GET` | `/api/locations/live` | All vehicles for Leaflet live map |
| `GET/POST` | `/api/drivers` | List or register drivers |
| `GET/PUT/DELETE` | `/api/drivers/<driver_id>` | View, edit, or deactivate driver |
| `POST` | `/api/drivers/<driver_id>/enrol-fingerprint` | Queue `REMOTE` enrolment command or map `MANUAL_LOCAL`/`SIMULATION` slot |
| `GET` | `/api/licences` | Stored licence records with live expiry evaluation |
| `GET` | `/api/trips` | Search/filter trips by vehicle, driver, status, date range |
| `POST` | `/api/trips/<session_id>/complete` | Manually complete an active trip |
| `GET` | `/api/events` | List suspected impact events |
| `POST` | `/api/events/<event_id>/confirm` | Confirm event & dispatch SMS |
| `POST` | `/api/events/<event_id>/cancel` | Cancel pending false-positive event |
| `GET` | `/api/notifications` | View SMS notification log |
| `POST` | `/api/notifications/test` | Send test alert through active provider |
| `GET` | `/api/devices` | List paired devices & recent commands |
| `POST` | `/api/devices/<device_id>/rotate-token` | Rotate device API token |
| `POST` | `/api/devices/<device_id>/commands` | Queue device command (`PING`, etc.) |
| `GET/PUT` | `/api/settings` | Read/update operational thresholds & SMS recipient |

## Audit changes
- Heartbeat response includes `config` (detection thresholds, windows, GPS interval).
- Accident event accepts optional `age_seconds` for buffered uploads. `driver_id` from devices is ignored.
- Command ack `status` must be `COMPLETED` or `FAILED`; enrolment also needs `result.fingerprint_id` equal to the requested slot.
- `PUT /api/settings` returns 400 for out-of-range values. Hard-deleting a vehicle with history returns 409.
