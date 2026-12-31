<p align="center">
  <img src="docs/images/project_banner.jpg" alt="Smart Vehicle Security and Monitoring System Banner" width="100%" />
</p>

<h1 align="center">IoT-Based Smart Vehicle Security &amp; Monitoring System</h1>
<p align="center">
  <strong>Biometric Driver Authentication (R307) &bull; Stored Driving Licence Validation &bull; Live GPS Tracking (NEO-M8N) &bull; Suspected Accident Detection (MPU6500)</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Controller-Raspberry%20Pi%20Pico%202%20W-c51a4a?style=flat-square" alt="Pico 2 W" />
  <img src="https://img.shields.io/badge/Firmware-MicroPython-1565c0?style=flat-square" alt="MicroPython" />
  <img src="https://img.shields.io/badge/Backend-Flask%20REST%20API-0f172a?style=flat-square" alt="Flask" />
  <img src="https://img.shields.io/badge/IMU-MPU6500%20(0x70)-6b21a8?style=flat-square" alt="MPU6500" />
  <img src="https://img.shields.io/badge/Maps-Leaflet%20%2B%20OSM-16a34a?style=flat-square" alt="Leaflet" />
  <img src="https://img.shields.io/badge/Tests-37%2F37%20Passed-16a34a?style=flat-square" alt="Tests Passed" />
  <img src="https://img.shields.io/badge/License-MIT-2563eb?style=flat-square" alt="MIT License" />
</p>

> **Educational Tabletop Prototype Disclaimer:**
> - Vehicle lock/unlock control (`GP20`) is strictly a **low-voltage demonstration indicator** (LED or small SG90 servo). Do **not** connect this system to real motorcycle ignition, immobilizer, starter, braking, or safety-critical electronics.
> - Driving licence validation checks **owner-managed stored records** inside the project database, **not** an official government driving licence registry.
> - Biometric fingerprint templates stay strictly inside the **R307 sensor module**. Only numeric template slot IDs are transmitted to the backend.
> - IMU threshold triggers are reported as **SUSPECTED IMPACT** events (never as confirmed real-world accidents).
> - Automated tests (`37/37`) and dashboard screenshots below run against **local simulation/demo data**; physical hardware bring-up on connected boards is pending.

---

## System Architecture

![System Architecture Diagram](docs/images/system_architecture.svg)

---

## Dashboard & Live Tracking Preview

### Fleet Overview & Multi-Vehicle Status
![Fleet Overview Dashboard](docs/images/dashboard_overview.png)

### Live Multi-Vehicle GPS Tracking (Leaflet.js + OpenStreetMap)
![Live GPS Tracking Map](docs/images/dashboard_live_tracking.png)

### Management Screens
| Vehicle Management | Driver & Fingerprint Enrolment |
| :---: | :---: |
| ![Vehicles Management](docs/images/dashboard_vehicles.png) | ![Driver Management](docs/images/dashboard_drivers.png) |

| Suspected Impact Events & Map | Secure Owner Login |
| :---: | :---: |
| ![Suspected Accident Events](docs/images/dashboard_events.png) | ![Owner Login Page](docs/images/login_page.png) |

---

## Hardware Wiring Schematic (Raspberry Pi Pico 2 W)

![Raspberry Pi Pico 2 W Wiring Schematic](docs/images/wiring_diagram.svg)

### Exact Hardware Components

1. **Raspberry Pi Pico 2 W** with header pins (RP2350, 3.3 V GPIO logic)
2. **R307** optical fingerprint sensor module (`UART0`, 57600 bps)
3. **NEO-M8N** GPS module with ceramic active antenna (`UART1`, 9600 bps)
4. **MPU6500** 6-axis accelerometer & gyroscope (`I2C0`, verified `WHO_AM_I = 0x70`, *not* MPU6050)
5. **16×2 LCD display** with PCF8574 I2C backpack (`0x27` / `0x3F`, via bidirectional 3.3 V ↔ 5 V shifter if backpack pulls up to 5 V)
6. **Green LED** (`GP14`) & **Red LED** (`GP15`) with 220–330 Ω resistors
7. **Active buzzer** driven via NPN transistor (2N2222 / S8050 + 1 kΩ resistor on `GP16`)
8. **Three push buttons** (`GP17` Trip/End, `GP18` Confirm/Simulate Impact, `GP19` Cancel Alert)
9. **Simulated tabletop lock output** (`GP20` — low-voltage LED or small SG90 servo)
10. Breadboard/PCB, regulated 5 V supply, jumper wires, resistors, and BSS138 logic-level shifter

See [docs/hardware_connections.md](docs/hardware_connections.md) and [docs/wiring_diagram.md](docs/wiring_diagram.md) for the complete pin mapping table, signal direction, and safe power distribution diagram.

---

## Key Features

- **Privacy-Preserving Biometric Auth:** Matching and enrolment execute locally inside the R307 module. Only integer slot IDs leave the Pico.
- **Fail-Closed Licence Validation:** Checks active status, expiry date, motorcycle category compatibility (`MCWG` / `MCWOG` / etc.), and vehicle assignment. Backend outages strictly leave the vehicle `LOCKED`.
- **Multi-Vehicle Architecture:** Manage `BIKE-001`, `BIKE-002`, `BIKE-003`, and future bikes from one dashboard with per-device hashed API tokens (`X-Device-ID` / `X-Device-Token`).
- **Real Heartbeat Online Detection:** Vehicles are shown `ONLINE` only when their latest heartbeat is within `HEARTBEAT_TIMEOUT_SECONDS`.
- **Strict GPS Validation:** NMEA checksum parsing on firmware + server-side rejection of `(0, 0)` and void fixes.
- **Suspected Impact Pipeline:** Dedicated MPU6500 driver with offset calibration, confirmation window, physical cancel button, cooldown suppression, and duplicate-key protection.
- **Configurable SMS Adapter:** Built-in `mock`, `textbee`, and `fast2sms` providers via `.env` (never exposing API keys to frontend or firmware).
- **Optional Cloud Mirror:** Server-side Firebase Realtime Database adapter in [cloud/cloud_service.py](cloud/cloud_service.py).

---

## Quick Start (Local Simulation Mode — No Cloud or Hardware Required)

### 1. Clone & Set Up Virtual Environment

**Windows (PowerShell):**
```powershell
git clone https://github.com/Abishek040/Smart-Vehicle-Security-and-Monitoring-System.git
cd Smart-Vehicle-Security-and-Monitoring-System
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS:**
```bash
git clone https://github.com/Abishek040/Smart-Vehicle-Security-and-Monitoring-System.git
cd Smart-Vehicle-Security-and-Monitoring-System
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment, Initialise Database & Create Owner Login

```bash
python scripts/setup_environment.py
python scripts/initialise_database.py --seed-demo
python scripts/create_admin.py
```

### 3. Start the Flask Backend & Dashboard

```bash
python scripts/run_development.py
```

Open `http://127.0.0.1:5000` and sign in with the owner credentials you created.

### 4. Simulate a Live Pico 2 W Vehicle Trip

In a second terminal:
```bash
# Authorised rider (Arun Kumar, slot #1) + GPS trail + simulated impact
python simulation/simulated_vehicle.py --fingerprint-id 1 --steps 5 --impact

# Expired licence rejection (slot #3)
python simulation/simulated_vehicle.py --fingerprint-id 3

# Unregistered fingerprint rejection (slot #99)
python simulation/simulated_vehicle.py --fingerprint-id 99
```

### 5. Run Automated Tests

```bash
pytest -v
```

---

## Repository Structure

```text
smart-vehicle-system/
├── backend/       # Flask REST API, SQLAlchemy models, auth, licence, GPS, impact & SMS services
├── frontend/      # Responsive dark-navy sidebar dashboard (HTML/CSS/JS + Leaflet/OSM)
├── firmware/      # Modular MicroPython firmware for Raspberry Pi Pico 2 W (17 modules)
├── cloud/         # Optional Firebase Realtime Database adapter, rules & deployment guide
├── simulation/    # Virtual Pico 2 W CLI simulator, GPS stream, MPU6500 events & demo seeder
├── tests/         # 37 automated pytest tests across 9 modules
├── scripts/       # Environment setup, DB init, owner account creation & dev server runner
└── docs/          # 16 engineering guides + audit/bug-fix reports + SVGs & live screenshots
```

---

## Documentation Index

| Document | Purpose |
| --- | --- |
| [docs/project_overview.md](docs/project_overview.md) | Objectives, scope, and safety boundaries |
| [docs/system_architecture.md](docs/system_architecture.md) | End-to-end architecture & sequence diagrams |
| [docs/hardware_components.md](docs/hardware_components.md) | Bill of materials & exact module checks |
| [docs/hardware_connections.md](docs/hardware_connections.md) | Complete Pico 2 W pin mapping & logic-level rules |
| [docs/wiring_diagram.md](docs/wiring_diagram.md) | Wiring & power distribution diagrams |
| [docs/database_design.md](docs/database_design.md) | Schema & ER diagram |
| [docs/api_documentation.md](docs/api_documentation.md) | Complete REST API reference |
| [docs/firmware_setup.md](docs/firmware_setup.md) | Flashing MicroPython & deploying `firmware/` |
| [docs/backend_setup.md](docs/backend_setup.md) | Flask backend configuration & production WSGI |
| [docs/dashboard_guide.md](docs/dashboard_guide.md) | Owner web dashboard walkthrough |
| [docs/sms_setup.md](docs/sms_setup.md) | Textbee, Fast2SMS, and mock SMS setup |
| [docs/testing_procedure.md](docs/testing_procedure.md) | Sensor-by-sensor & integration test checklist |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Common hardware, I2C, UART, Wi-Fi & API issues |
| [docs/BUG_FIX_REPORT.md](docs/BUG_FIX_REPORT.md) | Summary of audit bug fixes and test coverage |
| [docs/PROJECT_AUDIT_REPORT.md](docs/PROJECT_AUDIT_REPORT.md) | Full audit findings across backend, firmware, and frontend |
| [docs/FINAL_PROJECT_STATUS.md](docs/FINAL_PROJECT_STATUS.md) | Current verification status and pending hardware/cloud items |

---

## License

MIT License — see [LICENSE](LICENSE).
