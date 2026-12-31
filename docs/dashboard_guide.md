# Owner Web Dashboard Guide

1. **Overview** — Real-time summary counts (online/offline strictly from heartbeats), recent auth attempts, suspected impact alerts, activity feed, and latest valid locations.
2. **Vehicles** — Register new bikes (`BIKE-004`, etc.), pair Pico 2 W `DEVICE_ID`s, copy one-time device API tokens, and open per-vehicle history maps.
3. **Driver Management** — Create driver profiles, assign vehicles, and initiate **Fingerprint Enrolment**:
   - **REMOTE** queues an `ENROL_FINGERPRINT` command for the paired Pico 2 W (sets mapping `PENDING` until the driver physically scans their finger twice on the R307).
   - **MANUAL_LOCAL / SIMULATION** maps an already-enrolled or simulated slot ID (`0–999`).
4. **Licence Management** — Review stored licence records with live date-based expiry detection (non-government demo records).
5. **Live GPS Tracking** — Interactive Leaflet + OpenStreetMap map with multi-vehicle markers, detail panel, auto-refresh every 5 s, and stale-fix age indicators.
6. **Trip History** — Search and filter sessions by vehicle, driver, status, and dates; complete active trips if needed.
7. **Accident Events** — Inspect MPU6500 suspected impact events on the map and confirm (triggers SMS) or cancel pending alerts.
8. **Notifications** — Inspect SMS dispatch history and send test alerts using the configured adapter.
9. **Device Management** — Monitor controller heartbeats, Wi-Fi RSSI, firmware version, token hints, rotate compromised tokens, and send `PING` commands.
10. **Settings** — Tune heartbeat timeout, GPS reporting interval, impact thresholds, cooldown, and SMS recipient phone number.
