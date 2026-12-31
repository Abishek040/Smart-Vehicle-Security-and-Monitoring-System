# Testing Procedure

## 1. Automated Software Test Suite (`pytest`)
Also compile the firmware: `pip install mpy-cross`, then `python -m mpy_cross firmware/main.py` for each file.
Run:
```bash
pytest -v
```
Runs 37 tests. The original ones cover: registered driver auth, unknown rejection, valid/expired/mismatched licence, unassigned driver, trip creation & completion, GPS `(0,0)` rejection, suspected impact logging, duplicate/cooldown suppression, offline heartbeat timeout, SMS failure handling, and multi-vehicle data isolation.

## 2. Pre-Hardware Simulation Testing
1. Start backend: `python scripts/run_development.py`
2. Run valid rider + GPS + impact: `python simulation/simulated_vehicle.py --fingerprint-id 1 --steps 4 --impact`
3. Run expired licence test: `python simulation/simulated_vehicle.py --fingerprint-id 3` (demo slot 3 is expired)
4. Run unknown fingerprint test: `python simulation/simulated_vehicle.py --fingerprint-id 99`
5. Run GPS unavailable test: `python simulation/simulated_vehicle.py --fingerprint-id 1 --gps-offline --steps 2`

## 3. Physical Hardware Bring-Up Checklist (Perform One Module at a Time)
> **Status:** Physical hardware bring-up must be executed manually on actual boards before final demo.

- [ ] **Power rail check:** Verify 5 V and 3.3 V rails with multimeter and confirm common GND before attaching sensors.
- [ ] **LCD (I2C0 via shifter):** Confirm `0x27` or `0x3F` appears on `i2c.scan()` and text is crisp (tune contrast potentiometer).
- [ ] **MPU6500 (I2C0):** Confirm `WHO_AM_I` (`0x75`) returns **`0x70`**. Keep level for calibration; verify idle `acceleration_magnitude ≈ 1.0 g`.
- [ ] **LEDs / Buzzer / Buttons:** Verify GP14 (green), GP15 (red), GP16 (NPN buzzer), GP17/18/19 (active-low), GP20 (demo lock LED/servo).
- [ ] **R307 Fingerprint (UART0):** Confirm voltage safety on GP1, verify password ACK, enrol test finger into slot `#1`, confirm `scan_and_match()` returns `("MATCHED", 1)`.
- [ ] **NEO-M8N GPS (UART1):** Move antenna outdoors/near window; confirm valid `$GNGGA`/`$GNRMC` fix (non-zero coordinates) and verify dashboard marker moves.
- [ ] **End-to-End Integration:** Verify scan → unlock → trip → GPS trail → manual simulated impact button (GP18) → cancel test (GP19) → confirm alert → mock SMS logged → trip end (GP17) → locked.
