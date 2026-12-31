# Troubleshooting Guide

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `MPU6500 WHO_AM_I mismatch` (`0x68` instead of `0x70`) | Module is actually an MPU6050 (or clone) | Verify chip marking; this project requires genuine **MPU6500** (`0x70`) |
| 16×2 LCD lights up with blank boxes | Contrast pot misadjusted or wrong I2C address (`0x27` vs `0x3F`) | Turn blue trimmer pot slowly; check `i2c.scan()` and update `LCD_I2C_ADDR` |
| Pico 2 W resets or I2C glitches with LCD | 5 V pull-ups connected directly to GP4/GP5 | Insert bidirectional BSS138 3.3 V ↔ 5 V logic-level shifter immediately |
| R307 returns no ACK | Swapped TX/RX, wrong baudrate, or insufficient 5 V supply | Cross-wire GP0→RX & GP1←TX; confirm 57600 bps and common GND |
| NEO-M8N shows `GPS SIGNAL UNAVAILABLE` | Indoor test without sky view | Move ceramic antenna near window/outdoors; cold start may take 1–3 min |
| Pico cannot reach Flask on `127.0.0.1` | Pico tried reaching itself instead of laptop LAN IP | Set `API_BASE_URL` to laptop's Wi-Fi IP (`http://192.168.x.x:5000`) and run Flask with `FLASK_HOST=0.0.0.0` |
| API returns `401 Invalid device authentication token` | Wrong/rotated token in `config.py` | Rotate token in **Device Management** and paste the new token into `firmware/config.py` |
| Vehicle always shows `OFFLINE` on dashboard | Heartbeat older than `HEARTBEAT_TIMEOUT_SECONDS` (default 45s) | Check Wi-Fi connection, server reachability, and heartbeat interval |
| SMS shows `FAILED` | Missing `SMS_API_KEY` or `SMS_DEVICE_ID` | Verify `.env` values or switch `SMS_PROVIDER=mock` for local testing |
