"""Coordinates local R307 matching with fail-closed backend licence verification."""

import logger


class AuthenticationManager:
    def __init__(self, vehicle_id, api_client, leds, buzzer, lcd):
        self.vehicle_id = vehicle_id
        self.api_client = api_client
        self.leds = leds
        self.buzzer = buzzer
        self.lcd = lcd

    def authenticate(self, fingerprint_id, gps_payload=None):
        """Submit ONLY the integer fingerprint slot ID to the backend API.

        FAIL-CLOSED: If the backend is unreachable or returns an error, the
        simulated tabletop lock remains strictly LOCKED.
        """
        if fingerprint_id is None or fingerprint_id < 0:
            self.leds.set_rejected()
            self.buzzer.beep_reject()
            self.lcd.show_temporary("UNAUTHORISED", "ACCESS DENIED", 2500)
            # Log failed attempt if connectivity permits (no block)
            self.api_client.post(
                "/api/device/authentication",
                {
                    "vehicle_id": self.vehicle_id,
                    "fingerprint_id": -1,
                    "create_trip": False,
                },
                retry=False,
            )
            return False, None

        self.lcd.show("VERIFYING USER", "PLEASE WAIT...")
        payload = {
            "vehicle_id": self.vehicle_id,
            "fingerprint_id": int(fingerprint_id),
            "create_trip": True,
        }
        if gps_payload and gps_payload.get("gps_fix"):
            payload["latitude"] = gps_payload["latitude"]
            payload["longitude"] = gps_payload["longitude"]

        ok, resp = self.api_client.post("/api/device/authentication", payload, retry=True)

        # Handle HTTP 403 rejection payloads returned in resp["body"]
        if not ok:
            body = resp.get("body", {}) if isinstance(resp, dict) else {}
            if isinstance(body, dict) and "lcd_line1" in body:
                self.leds.set_rejected()
                self.buzzer.beep_reject()
                self.lcd.show_temporary(body.get("lcd_line1", "ACCESS DENIED"), body.get("lcd_line2", "VEHICLE LOCKED"), 3000)
                logger.warn("AUTH", "Rejected: {}".format(body.get("code")))
                return False, body

            # Fail closed on network/backend outage
            self.leds.set_rejected()
            self.buzzer.beep_reject()
            self.lcd.show_temporary("SERVER OFFLINE", "VEHICLE LOCKED", 3000)
            logger.error("AUTH", "Fail-closed: backend unreachable during authentication.")
            return False, None

        if resp.get("authorised"):
            self.leds.set_unlocked()
            self.buzzer.beep_success()
            self.lcd.show_temporary(
                resp.get("lcd_line1", "DRIVER VERIFIED"),
                resp.get("lcd_line2", "VEHICLE UNLOCKED"),
                3000,
            )
            logger.info("AUTH", "Authorised session_id={}".format(resp.get("session_id")))
            return True, resp

        self.leds.set_rejected()
        self.buzzer.beep_reject()
        self.lcd.show_temporary(
            resp.get("lcd_line1", "ACCESS DENIED"),
            resp.get("lcd_line2", "VEHICLE LOCKED"),
            3000,
        )
        return False, resp
