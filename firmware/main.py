"""Main non-blocking MicroPython entrypoint for Raspberry Pi Pico 2 W.

Educational tabletop bike prototype ONLY.
Lock/unlock control drives a low-voltage demonstration LED or small servo on GP20.
"""

import random
import time
import logger

try:
    import config
except ImportError:
    raise SystemExit("config.py missing: copy config.example.py to config.py and edit it.")

try:
    from machine import I2C, Pin, WDT
except ImportError:
    I2C = None
    Pin = None
    WDT = None

from accident_detector import AccidentDetector
from api_client import ApiClient
from authentication_manager import AuthenticationManager
from button_manager import ButtonManager
from buzzer import Buzzer
from device_manager import DeviceManager
from fingerprint import R307Fingerprint
from gps import NeoM8NGps
from lcd import I2cLcd16x2
from led_controller import LedController
from local_storage import LocalEventBuffer
from mpu6500 import MPU6500
from trip_manager import TripManager
from wifi_manager import WifiManager


_boot_id = "{:08x}".format(random.getrandbits(32))


def _read_imu(imu):
    try:
        return imu.read()
    except Exception as exc:  # loose wire or I2C glitch must not stop the loop
        logger.warn("MPU6500", "Read failed: {}".format(exc))
        return None


def _apply_config(cfg, detector, trip_mgr):
    if not cfg:
        return
    detector.accel_threshold_g = cfg.get("impact_accel_threshold_g", detector.accel_threshold_g)
    detector.gyro_threshold_dps = cfg.get("impact_gyro_threshold_dps", detector.gyro_threshold_dps)
    detector.confirm_window_s = int(cfg.get("event_confirmation_window_seconds", detector.confirm_window_s))
    detector.cooldown_s = int(cfg.get("accident_cooldown_seconds", detector.cooldown_s))
    trip_mgr.gps_interval_s = int(cfg.get("gps_reporting_interval_seconds", trip_mgr.gps_interval_s))


def _send_accident_event(api_client, storage, vehicle_id, trip_mgr, evt_type, sample, gps_payload):
    payload = {
        "vehicle_id": vehicle_id,
        "session_id": trip_mgr.session_id,
        "event_type": evt_type,
        "confirmed": True,
        "accel_x": sample.get("accel_x"),
        "accel_y": sample.get("accel_y"),
        "accel_z": sample.get("accel_z"),
        "gyro_x": sample.get("gyro_x"),
        "gyro_y": sample.get("gyro_y"),
        "gyro_z": sample.get("gyro_z"),
        "acceleration_magnitude": sample.get("acceleration_magnitude"),
        "gyroscope_magnitude": sample.get("gyroscope_magnitude"),
        "latitude": gps_payload.get("latitude") if gps_payload.get("gps_fix") else None,
        "longitude": gps_payload.get("longitude") if gps_payload.get("gps_fix") else None,
        "dedup_key": "{}-{}-{}".format(vehicle_id, _boot_id, time.ticks_ms()),
        "notes": "Reported from Pico 2 W ({}).".format(evt_type),
    }
    ok, _ = api_client.post("/api/device/accident-event", payload, retry=True)
    if not ok:
        storage.append("/api/device/accident-event", payload)
    return ok


def main():
    logger.info("MAIN", "Starting Smart Vehicle Firmware ({})".format(config.FIRMWARE_VERSION))

    # 1. Initialise I2C bus (shared by MPU6500 & 16x2 LCD via level shifter if 5V LCD)
    i2c = I2C(config.I2C_ID, sda=Pin(config.I2C_SDA_PIN), scl=Pin(config.I2C_SCL_PIN), freq=config.I2C_FREQ) if I2C else None

    lcd = I2cLcd16x2(i2c, address=config.LCD_I2C_ADDR, cols=config.LCD_COLS, rows=config.LCD_ROWS)
    lcd.init()
    lcd.show("SMART VEHICLE", "SYSTEM STARTING")

    leds = LedController(
        green_pin=config.LED_GREEN_PIN,
        red_pin=config.LED_RED_PIN,
        lock_pin=config.LOCK_OUTPUT_PIN,
        lock_mode=config.LOCK_OUTPUT_MODE,
        servo_locked_duty=config.SERVO_LOCKED_DUTY,
        servo_unlocked_duty=config.SERVO_UNLOCKED_DUTY,
    )
    buzzer = Buzzer(pin=config.BUZZER_PIN)
    buttons = ButtonManager(config.BTN_TRIP_PIN, config.BTN_CONFIRM_PIN, config.BTN_CANCEL_PIN)

    # 2. Initialise R307 fingerprint (UART0), NEO-M8N GPS (UART1), and MPU6500 (I2C0)
    fp = R307Fingerprint(config.FP_UART_ID, config.FP_TX_PIN, config.FP_RX_PIN, config.FP_BAUDRATE)
    fp.init()

    gps = NeoM8NGps(config.GPS_UART_ID, config.GPS_TX_PIN, config.GPS_RX_PIN, config.GPS_BAUDRATE)
    gps.init()

    imu = MPU6500(i2c, address=config.MPU6500_ADDR)
    try:
        if imu.init():
            imu.calibrate(samples=40)
    except Exception as exc:
        imu.available = False
        logger.error("MPU6500", "Disabled: {}".format(exc))

    # 3. Network, API client, and offline event buffer
    wifi = WifiManager(config.WIFI_SSID, config.WIFI_PASSWORD, config.WIFI_CONNECT_TIMEOUT_S)
    api = ApiClient(config.API_BASE_URL, config.DEVICE_ID, config.DEVICE_API_TOKEN, config.HTTP_TIMEOUT_S)
    storage = LocalEventBuffer(config.EVENT_BUFFER_FILE, config.MAX_BUFFERED_EVENTS)

    auth_mgr = AuthenticationManager(config.VEHICLE_ID, api, leds, buzzer, lcd)
    trip_mgr = TripManager(config.VEHICLE_ID, api, storage, leds, lcd, config.GPS_REPORT_INTERVAL_S)
    detector = AccidentDetector(
        accel_threshold_g=config.IMPACT_ACCEL_THRESHOLD_G,
        gyro_threshold_dps=config.IMPACT_GYRO_THRESHOLD_DPS,
        confirm_window_s=config.EVENT_CONFIRM_WINDOW_S,
        cooldown_s=config.EVENT_COOLDOWN_S,
    )
    dev_mgr = DeviceManager(
        config.DEVICE_ID,
        config.FIRMWARE_VERSION,
        api,
        wifi,
        fp,
        lcd,
        config.HEARTBEAT_INTERVAL_S,
        config.COMMAND_POLL_INTERVAL_S,
    )

    if wifi.connect(blocking=True):
        dev_mgr.send_heartbeat()
        lcd.show("SMART VEHICLE", "SYSTEM READY")
    else:
        lcd.show("WIFI DISCONNECTED", "OFFLINE MODE")

    wdt = WDT(timeout=config.WATCHDOG_TIMEOUT_MS) if (WDT and config.ENABLE_WATCHDOG) else None

    last_fp_poll_ms = 0
    last_imu_ms = 0
    last_flush_ms = 0
    latest_imu = None

    # 4. Non-blocking main event loop
    while True:
        if wdt:
            wdt.feed()

        now = time.ticks_ms()
        buzzer.tick()
        wifi.tick()
        gps.poll()
        # No slow network work while the driver is deciding on an alert.
        if not detector.pending:
            dev_mgr.tick(in_trip=trip_mgr.is_active)
            _apply_config(dev_mgr.remote_config, detector, trip_mgr)

        # Periodically flush offline buffer when back online
        if not detector.pending and wifi.is_connected() and time.ticks_diff(now, last_flush_ms) >= 15000:
            last_flush_ms = now
            storage.flush(api, max_batch=3)

        # Read push buttons
        btn = buttons.poll()
        if btn["trip"] and trip_mgr.is_active:
            trip_mgr.end(gps.get_payload())

        if btn["confirm"]:
            if detector.pending:
                evt_type, sample = detector.force_confirm_now()
                lcd.show_temporary("SUSPECTED IMPACT", "ALERT SENDING...", 3000)
                _send_accident_event(api, storage, config.VEHICLE_ID, trip_mgr, evt_type, sample, gps.get_payload())
            else:
                # Safe manual simulation button press for demonstration
                detector.trigger_manual_simulation(latest_imu)
                leds.set_alert()
                buzzer.beep_alert()
                lcd.show("SUSPECTED IMPACT", "BTN19 TO CANCEL")

        if btn["cancel"] and detector.cancel_pending():
            buzzer.stop()
            if trip_mgr.is_active:
                leds.set_unlocked()
            else:
                leds.set_locked()
            lcd.show_temporary("ALERT CANCELLED", "SYSTEM NORMAL", 2000)

        # Sample MPU6500 at configured interval
        if imu.available and time.ticks_diff(now, last_imu_ms) >= config.MPU_SAMPLE_INTERVAL_MS:
            last_imu_ms = now
            latest_imu = _read_imu(imu)
            if detector.evaluate_sample(latest_imu):
                leds.set_alert()
                buzzer.beep_alert()
                lcd.show("SUSPECTED IMPACT", "BTN19 TO CANCEL")

        # Escalate pending suspected impact if confirmation window expires
        exp_type, exp_sample = detector.check_confirmation_expired()
        if exp_type and exp_sample:
            lcd.show_temporary("SUSPECTED IMPACT", "ALERT SENDING...", 3000)
            _send_accident_event(api, storage, config.VEHICLE_ID, trip_mgr, exp_type, exp_sample, gps.get_payload())

        # Scan fingerprint when vehicle is locked and no impact confirmation is active
        if not trip_mgr.is_active and not detector.pending and fp.available:
            if time.ticks_diff(now, last_fp_poll_ms) >= 500:
                last_fp_poll_ms = now
                status, slot_id = fp.scan_and_match()
                if status == "MATCHED":
                    ok, resp = auth_mgr.authenticate(slot_id, gps.get_payload())
                    if ok and resp:
                        trip_mgr.start(resp.get("session_id"), resp.get("driver"))
                elif status == "NOT_FOUND":
                    auth_mgr.authenticate(None, gps.get_payload())

        # Active trip periodic GPS upload
        if trip_mgr.is_active:
            trip_mgr.tick_gps(gps.get_payload())

        # Default idle LCD messages when no transient message is active
        if not detector.pending and not lcd.is_showing_temp():
            if not wifi.is_connected():
                lcd.show("WIFI DISCONNECTED", "OFFLINE MODE")
            elif trip_mgr.is_active:
                gps_txt = "FIX: AVAILABLE" if gps.has_fresh_fix() else "GPS UNAVAILABLE"
                lcd.show("TRIP ACTIVE", gps_txt)
            else:
                lcd.show("SMART VEHICLE", "PLACE YOUR FINGER")
            if not trip_mgr.is_active:
                leds.set_red(False)

        time.sleep_ms(20)


if __name__ == "__main__":
    main()
