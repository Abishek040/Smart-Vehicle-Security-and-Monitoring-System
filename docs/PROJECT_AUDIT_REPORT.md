# Project Audit Report (31 Dec 2026)

## Architecture
Pico 2 W (MicroPython, `firmware/main.py`) -> Wi-Fi/JSON with `X-Device-ID` and `X-Device-Token` -> Flask (`backend/app.py`) -> SQLite via SQLAlchemy -> Jinja/JavaScript dashboard with Leaflet. SMS adapters: mock, Textbee, Fast2SMS. Optional Firebase mirror. Device commands are polled by the Pico and acknowledged.

Pins: R307 UART0 GP0/1; GPS UART1 GP8/9; MPU6500 and LCD on I2C0 GP4/5; LEDs GP14/15; buzzer GP16; buttons GP17-19; demo lock GP20.

## Scope of review
Read: firmware, backend, dashboard JavaScript, simulator, cloud adapter, hardware/setup/testing docs, and core tests. Not reviewed line by line: CSS, template markup, SVG diagrams, remaining docs.

## Implemented before the audit
Owner login, vehicle/driver/device management, fingerprint-ID authentication with licence checks, trips, GPS, suspected impacts, mock SMS, dashboard pages, simulator, 21 passing tests.

## Findings
- Critical: firmware could not start (`trip_manager.py` syntax unsupported by MicroPython); a replayed trip end could end a newer trip; GPS buffering could evict accident events; sensor errors stopped the main loop.
- Medium: see `BUG_FIX_REPORT.md`.
- Missing: Firebase sync was never called; dashboard detection settings had no effect.
- Security: placeholder secret key accepted; demo device tokens are public in the repository.
- Hardware: R307 TX level and LCD pull-up voltage must be measured before wiring.
