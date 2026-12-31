# Final Project Status

## Verified in software
37 automated tests; all firmware files compile with mpy-cross; 23 dashboard pages and APIs return 200; simulator run against a live server (valid driver, unknown finger, GPS loss, impact with mock SMS).

## Partial
- Firmware HTTP calls still block. A server outage can delay sensor sampling by several seconds, so short impacts can be missed. A fix needs `_thread` or `uasyncio`.
- Watchdog stays disabled: enrolment and HTTP retries can exceed 8 s.
- A pending alert lives only on the Pico. If it loses power during the confirmation window, nothing is sent.
- Failed SMS is retried from the Events page, not automatically.
- Firebase mirrors GPS and events only, synchronously.
- A device command whose reply is lost stays `SENT` and is not resent.
- No CSRF tokens (session cookie is SameSite=Lax). The first-owner setup API is open until an owner exists.

## Awaiting hardware
Boot on a Pico 2 W, R307 enrol/match, GPS fix, MPU6500 ID and thresholds, LCD, LEDs, buzzer, buttons, Wi-Fi recovery, offline buffer.

## Awaiting credentials
Real SMS delivery and Firebase.

## Before a demo
Set `FLASK_HOST=0.0.0.0` so the Pico can reach the laptop. Do not use seeded demo tokens with real hardware: rotate the token in Device Management.
