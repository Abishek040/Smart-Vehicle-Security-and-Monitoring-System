# Bug Fix Report

"pytest" = covered by an automated test. "Compile" = passes mpy-cross only. "Review" = changed but not executed.

| Issue | File | Cause | Fix | Test result |
|---|---|---|---|---|
| Firmware fails at import | firmware/trip_manager.py | `{**dict}` unsupported | `dict.update` | Compile |
| Old trip end closes new trip | trip_service.py | Fallback to active trip | Ignore stale session | pytest |
| Other vehicle's trip/driver linked | accident_service.py, gps_service.py, device_routes.py | Device IDs trusted | Verify ownership | pytest (event, GPS) |
| Buffered events lost or mistimed | accident_service.py, local_storage.py | Upload time used | Send event age | pytest |
| Cancelled event could be confirmed and send SMS | accident_service.py | No state check | State guard | pytest |
| Server error on reused slot | driver_routes.py | Stale mapping holds slot | Release it | pytest |
| Re-enrolment moved slot; unproven success accepted | driver_routes.py, device_routes.py | No slot check | Reuse slot, require sensor's slot | pytest |
| Orphan vehicle on device conflict | vehicle_routes.py | Commit before check | Check first | pytest |
| Hard delete crashed | vehicle_routes.py | Trips require vehicle | Refuse with 409 | pytest |
| Invalid settings / limit accepted or crashed | dashboard_routes.py, location_routes.py | No validation | Range checks | pytest |
| `.env` owner phone ignored | sms_service.py | Seeded placeholder wins | Treat as unset | pytest |
| Dashboard thresholds unused | device_routes.py, main.py | Never sent to Pico | Sent in heartbeat | pytest (server side) |
| Corrupt sensor reply accepted | fingerprint.py | No checksum check | Verify checksum | pytest |
| Full buffer evicted accidents; rejected entries retried forever | local_storage.py, trip_manager.py | One FIFO, GPS buffered | Priority, drop 4xx, no GPS buffer | pytest (buffer) |
| Calibration wrong if module tilted | mpu6500.py | Assumed Z up | Correct along gravity | pytest |
| IMU error stopped firmware | main.py | No exception handling | Catch and log | Compile |
| Same finger in two slots | fingerprint.py | No search on enrol | Duplicate check | Compile |
| Network/enrolment blocked alert handling | main.py, device_manager.py | Blocking calls | Skip while pending; no enrol in trip | Compile |
| Missing config gave confusing import error | main.py | Wrong module name | Clear message | Compile |
| Other-vehicle driver named in auth log | authentication_service.py | Slot IDs are per sensor | Do not attribute | pytest (rejection) |
| Unknown vehicle type accepted any licence | validators.py | Permissive default | Reject | Review |
| Weak secret key; login redirect | app.py, auth_routes.py | Placeholder; backslash | Random key; block | Review |
| SMS failures | sms_service.py | No validation/retry; Fast2SMS refusal read as accepted | Validate, retry connect timeout, check body | Review |
| Firebase never written | app.py, services | Adapter unused | Mirror GPS and events | Review (no credentials) |
| Deactivated vehicle kept active trip | vehicle_routes.py | Not closed | Complete trip | Review |
| Dashboard: silent failures, map offline crash, no SMS retry or driver reactivate | frontend | Missing handling | Added | Syntax check only |
