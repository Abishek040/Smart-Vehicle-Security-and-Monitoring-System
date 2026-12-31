# Database Design & ER Diagram

The backend uses **SQLAlchemy ORM** with SQLite by default for effortless local development, and can mirror key records to **Firebase Realtime Database** via `cloud/cloud_service.py` when `FIREBASE_ENABLED=1`.

## Entity-Relationship Diagram

```mermaid
erDiagram
    VEHICLES ||--o| DEVICES : "paired with"
    VEHICLES ||--o{ DRIVER_VEHICLE_ASSIGNMENTS : "authorises"
    DRIVERS ||--o{ DRIVER_VEHICLE_ASSIGNMENTS : "assigned to"
    DRIVERS ||--o{ FINGERPRINT_MAPPINGS : "slot id"
    VEHICLES ||--o{ FINGERPRINT_MAPPINGS : "stored on"
    DEVICES ||--o{ DEVICE_COMMANDS : "receives"
    VEHICLES ||--o{ TRIPS : "runs"
    DRIVERS ||--o{ TRIPS : "drives"
    TRIPS ||--o{ GPS_LOCATIONS : "logs"
    VEHICLES ||--o{ GPS_LOCATIONS : "reports"
    VEHICLES ||--o{ ACCIDENT_EVENTS : "records"
    DRIVERS ||--o{ ACCIDENT_EVENTS : "associated"
    TRIPS ||--o{ ACCIDENT_EVENTS : "during"
    ACCIDENT_EVENTS ||--o{ NOTIFICATIONS : "triggers"
```

## Tables Summary

| Table | Primary Key | Key Columns & Notes |
| --- | --- | --- |
| `users` | `id` | `username`, `email`, `password_hash`, `role` (Owner login) |
| `vehicles` | `vehicle_id` | `vehicle_name`, `registration_number`, `vehicle_type`, `active_status`, `lock_status`, `trip_status`, `is_demo` |
| `devices` | `device_id` | `vehicle_id` (unique FK), `api_token_hash` (SHA-256), `last_seen`, `firmware_version`, `rssi_dbm` |
| `drivers` | `driver_id` | `full_name`, `phone`, `email`, `licence_number`, `licence_category`, `licence_expiry_date`, `licence_status` |
| `driver_vehicle_assignments` | `id` | Unique `(driver_id, vehicle_id)`, `is_active` |
| `fingerprint_mappings` | `mapping_id` | Unique `(vehicle_id, fingerprint_id)`, `enrolment_status` (`PENDING`/`ENROLLED`/`FAILED`). **No biometric template stored.** |
| `trips` | `session_id` | `vehicle_id`, `driver_id`, `start_time`, `end_time`, `trip_status`, start/last lat/lon |
| `gps_locations` | `location_id` | `vehicle_id`, `session_id`, `latitude`, `longitude`, `speed`, `gps_fix`, `satellites`, `recorded_at` (indexed) |
| `sensor_telemetry` | `id` | MPU6500 calibrated `accel_*`, `gyro_*`, magnitudes |
| `authentication_attempts` | `id` | Audit log of allowed & denied auth attempts |
| `accident_events` | `event_id` | `vehicle_id`, `driver_id`, `session_id`, GPS snapshot, accel/gyro magnitudes, `event_type`, `event_status`, `confirmation_status`, `dedup_key` |
| `notifications` | `notification_id` | `event_id`, `recipient`, `message`, `provider`, `notification_status`, `provider_response` |
| `device_commands` | `command_id` | `device_id`, `command_type`, `command_payload`, `command_status`, `acknowledged_at` |
| `system_settings` | `key` | Editable thresholds, heartbeat timeout, and SMS recipient |
