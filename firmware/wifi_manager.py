"""Non-blocking Wi-Fi connection manager for Raspberry Pi Pico 2 W."""

import time
import logger

try:
    import network
except ImportError:
    network = None


class WifiManager:
    def __init__(self, ssid, password, connect_timeout_s=15, reconnect_interval_s=15):
        self.ssid = ssid
        self.password = password
        self.connect_timeout_s = connect_timeout_s
        self.reconnect_interval_s = reconnect_interval_s
        self._last_attempt_ms = -reconnect_interval_s * 1000
        self.wlan = network.WLAN(network.STA_IF) if network else None

    def is_connected(self):
        if self.wlan is None:
            return False
        try:
            return bool(self.wlan.isconnected())
        except Exception:
            return False

    def ip_address(self):
        if not self.is_connected():
            return None
        try:
            return self.wlan.ifconfig()[0]
        except Exception:
            return None

    def rssi(self):
        if not self.is_connected():
            return None
        try:
            return int(self.wlan.status("rssi"))
        except Exception:
            return None

    def connect(self, blocking=True):
        if self.wlan is None:
            logger.warn("WIFI", "network module unavailable (host mode).")
            return False
        if self.is_connected():
            return True

        self.wlan.active(True)
        logger.info("WIFI", "Connecting to SSID '{}'...".format(self.ssid))
        self.wlan.connect(self.ssid, self.password)
        self._last_attempt_ms = time.ticks_ms()

        if not blocking:
            return False

        start = time.ticks_ms()
        while not self.is_connected():
            if time.ticks_diff(time.ticks_ms(), start) > self.connect_timeout_s * 1000:
                logger.warn("WIFI", "Wi-Fi connection timed out.")
                return False
            time.sleep_ms(250)

        logger.info("WIFI", "Connected! IP={}".format(self.ip_address()))
        return True

    def tick(self):
        """Periodically attempt reconnection without blocking the main loop."""
        if self.is_connected() or self.wlan is None:
            return
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_attempt_ms) >= self.reconnect_interval_s * 1000:
            self.connect(blocking=False)
