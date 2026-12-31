"""Active trip session tracking and periodic GPS upload manager."""

import time
import logger


class TripManager:
    def __init__(self, vehicle_id, api_client, storage, leds, lcd, gps_interval_s=5):
        self.vehicle_id = vehicle_id
        self.api_client = api_client
        self.storage = storage
        self.leds = leds
        self.lcd = lcd
        self.gps_interval_s = gps_interval_s

        self.session_id = None
        self.active_driver = None
        self.is_active = False
        self._last_gps_push_ms = 0

    def start(self, session_id, driver_info=None):
        self.session_id = session_id
        self.active_driver = driver_info or {}
        self.is_active = True
        self._last_gps_push_ms = 0
        logger.info("TRIP", "Started trip {}".format(session_id))

    def end(self, gps_payload=None):
        if not self.is_active:
            return False
        payload = {"vehicle_id": self.vehicle_id, "session_id": self.session_id}
        if gps_payload and gps_payload.get("gps_fix"):
            payload["latitude"] = gps_payload["latitude"]
            payload["longitude"] = gps_payload["longitude"]

        ok, _ = self.api_client.post("/api/device/trip/end", payload, retry=True)
        if not ok:
            self.storage.append("/api/device/trip/end", payload)

        self.session_id = None
        self.active_driver = None
        self.is_active = False
        self.leds.set_locked()
        self.lcd.show_temporary("TRIP COMPLETED", "SYSTEM LOCKED", 2500)
        logger.info("TRIP", "Trip ended; simulated lock returned to LOCKED.")
        return True

    def tick_gps(self, gps_payload):
        if not self.is_active:
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_gps_push_ms) < self.gps_interval_s * 1000:
            return
        self._last_gps_push_ms = now

        if not gps_payload or not gps_payload.get("gps_fix"):
            if not self.lcd.is_showing_temp():
                self.lcd.show("GPS SIGNAL", "UNAVAILABLE")
            return

        payload = {
            "vehicle_id": self.vehicle_id,
            "session_id": self.session_id,
        }
        payload.update(gps_payload)  # MicroPython has no {**dict} syntax
        # Periodic positions are not buffered: replayed old fixes would look
        # current and could push accident events out of the small buffer.
        self.api_client.post("/api/device/gps", payload, retry=False)
