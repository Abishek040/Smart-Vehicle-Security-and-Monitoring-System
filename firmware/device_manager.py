"""Periodic heartbeat sender and remote command poller (incl. ENROL_FINGERPRINT)."""

import time
import logger


class DeviceManager:
    def __init__(
        self,
        device_id,
        firmware_version,
        api_client,
        wifi,
        fingerprint,
        lcd,
        heartbeat_interval_s=15,
        command_poll_interval_s=10,
    ):
        self.device_id = device_id
        self.firmware_version = firmware_version
        self.api_client = api_client
        self.wifi = wifi
        self.fingerprint = fingerprint
        self.lcd = lcd
        self.heartbeat_interval_s = heartbeat_interval_s
        self.command_poll_interval_s = command_poll_interval_s
        self._last_hb_ms = -heartbeat_interval_s * 1000
        self._last_poll_ms = 0
        self.remote_config = None
        self._in_trip = False

    def send_heartbeat(self):
        if not self.wifi.is_connected():
            return False
        payload = {
            "device_id": self.device_id,
            "firmware_version": self.firmware_version,
            "rssi_dbm": self.wifi.rssi(),
        }
        ok, resp = self.api_client.post("/api/device/heartbeat", payload, retry=False)
        if ok and isinstance(resp, dict):
            self.remote_config = resp.get("config")
        self._last_hb_ms = time.ticks_ms()
        return ok

    def tick(self, in_trip=False):
        self._in_trip = in_trip
        if not self.wifi.is_connected():
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_hb_ms) >= self.heartbeat_interval_s * 1000:
            self.send_heartbeat()

        if time.ticks_diff(now, self._last_poll_ms) >= self.command_poll_interval_s * 1000:
            self._last_poll_ms = now
            self._poll_commands()

    def _poll_commands(self):
        ok, resp = self.api_client.get("/api/device/commands")
        if not ok:
            return
        commands = resp.get("commands", []) if isinstance(resp, dict) else []
        for cmd in commands:
            self._handle_command(cmd)

    def _handle_command(self, cmd):
        cmd_id = cmd.get("command_id")
        cmd_type = cmd.get("command_type", "")
        payload = cmd.get("command_payload", {}) or {}
        logger.info("DEVICE", "Executing command {} ({})".format(cmd_id, cmd_type))

        if cmd_type == "PING":
            self.api_client.post(
                "/api/device/command-ack",
                {"command_id": cmd_id, "status": "COMPLETED", "result_message": "PONG from Pico 2 W"},
            )
            return

        if cmd_type == "ENROL_FINGERPRINT":
            slot_id = int(payload.get("suggested_slot_id", 1))
            if self._in_trip:  # enrolment blocks impact monitoring
                self.api_client.post(
                    "/api/device/command-ack",
                    {"command_id": cmd_id, "status": "FAILED", "result_message": "Trip active; retry when parked"},
                )
                return
            ok, msg = self.fingerprint.enroll_finger(
                slot_id,
                lcd_callback=lambda l1, l2: self.lcd.show(l1, l2),
            )
            self.api_client.post(
                "/api/device/command-ack",
                {
                    "command_id": cmd_id,
                    "status": "COMPLETED" if ok else "FAILED",
                    "result_message": msg,
                    "result": {"fingerprint_id": slot_id} if ok else {},
                },
            )
            self.lcd.show_temporary("ENROL SUCCESS" if ok else "ENROL FAILED", "SLOT #{}".format(slot_id), 2500)
            return

        if cmd_type == "DELETE_FINGERPRINT":
            slot_id = int(payload.get("fingerprint_id", -1))
            ok = slot_id >= 0 and self.fingerprint.delete_slot(slot_id)
            self.api_client.post(
                "/api/device/command-ack",
                {"command_id": cmd_id, "status": "COMPLETED" if ok else "FAILED", "result_message": "Deleted" if ok else "Failed"},
            )
            return

        self.api_client.post(
            "/api/device/command-ack",
            {"command_id": cmd_id, "status": "FAILED", "result_message": "Unsupported command"},
        )
