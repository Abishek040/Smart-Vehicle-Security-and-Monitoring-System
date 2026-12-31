"""u-blox NEO-M8N GPS module UART NMEA parser for Raspberry Pi Pico 2 W.

Parses $GNGGA/$GPGGA and $GNRMC/$GPRMC sentences with checksum verification.
Strictly rejects invalid fixes and (0.0, 0.0) null-island coordinates.
"""

import time
import logger

try:
    from machine import UART, Pin
except ImportError:
    UART = None
    Pin = None


def verify_nmea_checksum(sentence):
    if not sentence.startswith("$") or "*" not in sentence:
        return False
    body, _, csum_str = sentence[1:].partition("*")
    try:
        expected = int(csum_str.strip()[:2], 16)
    except ValueError:
        return False
    calc = 0
    for ch in body:
        calc ^= ord(ch)
    return calc == expected


def _nmea_to_decimal(coord_str, hemi):
    if not coord_str or not hemi:
        return None
    try:
        val = float(coord_str)
    except ValueError:
        return None
    deg = int(val // 100)
    minutes = val - deg * 100
    dec = deg + minutes / 60.0
    if hemi in ("S", "W"):
        dec = -dec
    return round(dec, 6)


def parse_nmea_sentence(sentence, state):
    """Update GPS state dict from a single NMEA sentence string."""
    s = sentence.strip()
    if not verify_nmea_checksum(s):
        return False
    parts = s.split("*")[0].split(",")
    msg = parts[0]

    # GGA: fix quality, satellites, lat/lon
    if msg in ("$GPGGA", "$GNGGA") and len(parts) >= 10:
        fix_q = int(parts[6]) if parts[6].isdigit() else 0
        sats = int(parts[7]) if parts[7].isdigit() else 0
        state["satellites"] = sats
        if fix_q > 0:
            lat = _nmea_to_decimal(parts[2], parts[3])
            lon = _nmea_to_decimal(parts[4], parts[5])
            if lat is not None and lon is not None and not (abs(lat) < 1e-6 and abs(lon) < 1e-6):
                state["latitude"] = lat
                state["longitude"] = lon
                state["gps_fix"] = True
                state["last_fix_ms"] = time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.time() * 1000)
                return True
        state["gps_fix"] = False
        return False

    # RMC: active/void flag, lat/lon, speed in knots, UTC date/time
    if msg in ("$GPRMC", "$GNRMC") and len(parts) >= 10:
        status = parts[2]
        if status == "A":
            lat = _nmea_to_decimal(parts[3], parts[4])
            lon = _nmea_to_decimal(parts[5], parts[6])
            if lat is not None and lon is not None and not (abs(lat) < 1e-6 and abs(lon) < 1e-6):
                state["latitude"] = lat
                state["longitude"] = lon
                state["gps_fix"] = True
                state["last_fix_ms"] = time.ticks_ms() if hasattr(time, "ticks_ms") else int(time.time() * 1000)
                if parts[7]:
                    try:
                        # Convert knots to km/h
                        state["speed"] = round(float(parts[7]) * 1.852, 2)
                    except ValueError:
                        pass
                if len(parts[1]) >= 6 and len(parts[9]) >= 6:
                    t = parts[1]
                    d = parts[9]
                    state["gps_timestamp"] = "20{}-{}-{}T{}:{}:{}Z".format(
                        d[4:6], d[2:4], d[0:2], t[0:2], t[2:4], t[4:6]
                    )
                return True
        state["gps_fix"] = False
    return False


class NeoM8NGps:
    def __init__(self, uart_id=1, tx_pin=8, rx_pin=9, baudrate=9600, fix_timeout_s=10):
        self.uart_id = uart_id
        self.tx_pin = tx_pin
        self.rx_pin = rx_pin
        self.baudrate = baudrate
        self.fix_timeout_s = fix_timeout_s
        self.uart = None
        self._rx_buf = ""
        self.state = {
            "gps_fix": False,
            "latitude": None,
            "longitude": None,
            "speed": None,
            "satellites": 0,
            "gps_timestamp": None,
            "last_fix_ms": 0,
        }

    def init(self):
        if UART is None:
            logger.warn("GPS", "machine.UART unavailable (host mode).")
            return False
        try:
            self.uart = UART(
                self.uart_id,
                baudrate=self.baudrate,
                tx=Pin(self.tx_pin),
                rx=Pin(self.rx_pin),
                timeout=100,
            )
            logger.info("GPS", "NEO-M8N listening on UART{} ({} bps).".format(self.uart_id, self.baudrate))
            return True
        except Exception as exc:
            logger.error("GPS", "Init failed: {}".format(exc))
            return False

    def poll(self):
        """Read available UART bytes non-blockingly and parse complete NMEA lines."""
        if not self.uart:
            return
        try:
            if self.uart.any():
                raw = self.uart.read()
                if raw:
                    self._rx_buf += raw.decode("ascii", "ignore")
                    while "\n" in self._rx_buf:
                        line, self._rx_buf = self._rx_buf.split("\n", 1)
                        line = line.strip()
                        if line.startswith("$"):
                            parse_nmea_sentence(line, self.state)
                    if len(self._rx_buf) > 512:
                        self._rx_buf = ""
        except Exception as exc:
            logger.warn("GPS", "UART poll error: {}".format(exc))

    def has_fresh_fix(self):
        if not self.state["gps_fix"] or self.state["latitude"] is None:
            return False
        age_ms = time.ticks_diff(time.ticks_ms(), self.state["last_fix_ms"])
        return age_ms <= self.fix_timeout_s * 1000

    def get_payload(self):
        valid = self.has_fresh_fix()
        return {
            "gps_fix": valid,
            "latitude": self.state["latitude"] if valid else None,
            "longitude": self.state["longitude"] if valid else None,
            "speed": self.state["speed"] if valid else None,
            "satellites": self.state["satellites"],
            "gps_timestamp": self.state["gps_timestamp"],
        }
