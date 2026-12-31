# Pico 2 W MicroPython Firmware Setup

## 1. Flash MicroPython onto Raspberry Pi Pico 2 W
1. Download the latest official **MicroPython UF2 for Raspberry Pi Pico 2 W (RP2350)** from [micropython.org/download/RPI_PICO2_W](https://micropython.org/download/RPI_PICO2_W/).
2. Hold the **BOOTSEL** button on the Pico 2 W while plugging it into USB.
3. Release BOOTSEL once the `RP2350` drive mounts.
4. Drag and drop the `.uf2` file onto the drive. It will reboot into MicroPython.

## 2. Configure `config.py`
1. Copy `firmware/config.example.py` to `firmware/config.py`.
2. Update:
   - `WIFI_SSID` and `WIFI_PASSWORD` (2.4 GHz network)
   - `API_BASE_URL` (your laptop's LAN IP when running locally, e.g. `http://192.168.1.100:5000`, or HTTPS URL in production)
   - `DEVICE_ID` (`PICO-BIKE-001`) and `VEHICLE_ID` (`BIKE-001`)
   - `DEVICE_API_TOKEN` (copy from **Device Management** or **Vehicles** modal in the web dashboard)
   - `LOCK_OUTPUT_MODE`: `"LED"` or `"SERVO"`

## 3. Upload Firmware Files
Using **Thonny IDE** or `mpremote`:
```bash
pip install mpremote
mpremote connect auto fs cp firmware/*.py :
```
> Verify `config.py` (not just `config.example.py`) is copied to the Pico root directory.

## 4. Safe Serial Monitoring
Run `mpremote repl` (or click Run in Thonny) and confirm startup logs show:
- `[INFO] [LCD] 16x2 LCD initialized at 0x27.`
- `[INFO] [R307] Sensor ready on UART0 (57600 bps).`
- `[INFO] [GPS] NEO-M8N listening on UART1 (9600 bps).`
- `[INFO] [MPU6500] Verified WHO_AM_I = 0x70 at I2C addr 0x68.`
- `[INFO] [WIFI] Connected! IP=...`

## 5. Let the Pico reach your laptop
Set `FLASK_HOST=0.0.0.0` in `.env`, allow TCP 5000 through the laptop firewall (trusted network only), and use the laptop's LAN IP in `API_BASE_URL`. Rotate any demo device token first.
