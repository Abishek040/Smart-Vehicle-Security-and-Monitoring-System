"""R307 optical fingerprint sensor MicroPython driver (UART binary protocol).

PRIVACY INVARIANT:
  This driver ONLY performs on-module matching and on-module enrolment.
  Fingerprint images and biometric templates are NEVER extracted or uploaded.
  Only the integer template slot ID (0..999) is returned to the caller.

Hardware Note:
  Default R307 baudrate is 57600 (8N1).
  Verify whether your specific R307 breakout uses 3.3 V or 5 V UART logic before
  wiring to Pico 2 W GP0/GP1 (Pico GPIOs are NOT 5 V tolerant).
"""

import struct
import time
import logger

try:
    from machine import UART, Pin
except ImportError:
    UART = None
    Pin = None

PACKET_HEADER = b"\xEF\x01"
DEFAULT_ADDRESS = b"\xFF\xFF\xFF\xFF"

PID_COMMAND = 0x01
PID_ACK = 0x07

CMD_GEN_IMG = 0x01
CMD_IMG2TZ = 0x02
CMD_SEARCH = 0x04
CMD_REG_MODEL = 0x05
CMD_STORE = 0x06
CMD_DELETE = 0x0C
CMD_VERIFY_PWD = 0x13
CMD_TEMPLATE_NUM = 0x1D

ACK_OK = 0x00
ACK_NO_FINGER = 0x02
ACK_NOT_FOUND = 0x09


class R307Fingerprint:
    def __init__(self, uart_id=0, tx_pin=0, rx_pin=1, baudrate=57600, timeout_ms=800):
        self.uart_id = uart_id
        self.tx_pin = tx_pin
        self.rx_pin = rx_pin
        self.baudrate = baudrate
        self.timeout_ms = timeout_ms
        self.uart = None
        self.available = False

    def init(self):
        if UART is None:
            logger.warn("R307", "machine.UART unavailable (host mode).")
            return False
        try:
            self.uart = UART(
                self.uart_id,
                baudrate=self.baudrate,
                tx=Pin(self.tx_pin),
                rx=Pin(self.rx_pin),
                timeout=self.timeout_ms,
            )
            self._flush()
            ok = self.verify_password(0x00000000)
            self.available = ok
            if ok:
                logger.info("R307", "Sensor ready on UART{} ({} bps).".format(self.uart_id, self.baudrate))
            else:
                logger.warn("R307", "No valid ACK from R307 (check wiring, VCC, baudrate).")
            return ok
        except Exception as exc:
            logger.error("R307", "Init failed: {}".format(exc))
            self.available = False
            return False

    def _flush(self):
        if self.uart and self.uart.any():
            try:
                self.uart.read()
            except Exception:
                pass

    def _send_command(self, payload):
        length = len(payload) + 2
        checksum = (PID_COMMAND + ((length >> 8) & 0xFF) + (length & 0xFF) + sum(payload)) & 0xFFFF
        frame = PACKET_HEADER + DEFAULT_ADDRESS + bytes([PID_COMMAND]) + struct.pack(">H", length) + bytes(payload) + struct.pack(">H", checksum)
        self._flush()
        self.uart.write(frame)

    def _read_ack(self, timeout_ms=None):
        limit = timeout_ms if timeout_ms is not None else self.timeout_ms
        start = time.ticks_ms()
        buf = bytearray()
        while time.ticks_diff(time.ticks_ms(), start) < limit:
            if self.uart.any():
                chunk = self.uart.read()
                if chunk:
                    buf.extend(chunk)
                    if len(buf) >= 12:
                        idx = buf.find(PACKET_HEADER)
                        if idx >= 0 and len(buf) >= idx + 9:
                            pkt_len = struct.unpack(">H", buf[idx + 7:idx + 9])[0]
                            total = idx + 9 + pkt_len
                            if len(buf) >= total:
                                pid = buf[idx + 6]
                                data = bytes(buf[idx + 9:total - 2])
                                checksum = sum(buf[idx + 6:total - 2]) & 0xFFFF
                                if checksum != struct.unpack(">H", buf[total - 2:total])[0]:
                                    return None, b""  # corrupted reply: fail closed
                                if pid == PID_ACK and len(data) >= 1:
                                    return data[0], data[1:]
            time.sleep_ms(10)
        return None, b""

    def verify_password(self, password=0):
        pwd_bytes = struct.pack(">I", password)
        self._send_command(bytes([CMD_VERIFY_PWD]) + pwd_bytes)
        code, _ = self._read_ack()
        return code == ACK_OK

    def get_template_count(self):
        if not self.uart:
            return None
        self._send_command(bytes([CMD_TEMPLATE_NUM]))
        code, data = self._read_ack()
        if code == ACK_OK and len(data) >= 2:
            return struct.unpack(">H", data[:2])[0]
        return None

    def scan_and_match(self):
        """Non-blocking single poll against R307 local template database.

        Returns tuple: (status, fingerprint_id_or_None)
          - ("NO_FINGER", None)
          - ("MATCHED", int_slot_id)
          - ("NOT_FOUND", None)
          - ("ERROR", None)
        """
        if not self.uart:
            return "ERROR", None

        self._send_command(bytes([CMD_GEN_IMG]))
        code, _ = self._read_ack(timeout_ms=450)
        if code is None:
            return "ERROR", None
        if code == ACK_NO_FINGER:
            return "NO_FINGER", None
        if code != ACK_OK:
            return "ERROR", None

        # Convert captured image into CharBuffer 1 (kept strictly inside R307 RAM)
        self._send_command(bytes([CMD_IMG2TZ, 0x01]))
        code, _ = self._read_ack(timeout_ms=700)
        if code != ACK_OK:
            return "ERROR", None

        # Search slots 0..1000 locally inside R307
        self._send_command(bytes([CMD_SEARCH, 0x01]) + struct.pack(">HH", 0x0000, 0x03E8))
        code, data = self._read_ack(timeout_ms=900)
        if code == ACK_OK and len(data) >= 4:
            page_id, _score = struct.unpack(">HH", data[:4])
            logger.info("R307", "Matched local template slot #{}".format(page_id))
            return "MATCHED", int(page_id)
        if code == ACK_NOT_FOUND:
            return "NOT_FOUND", None
        return "ERROR", None

    def enroll_finger(self, slot_id, lcd_callback=None, timeout_s=15):
        """Two-pass local enrolment into R307 flash slot `slot_id`.

        Returns: (ok: bool, message: str)
        """
        if not self.uart:
            return False, "R307 UART not initialized"

        def _notify(l1, l2):
            if lcd_callback:
                lcd_callback(l1, l2)

        def _wait_capture(buffer_id):
            deadline = time.ticks_add(time.ticks_ms(), timeout_s * 1000)
            while time.ticks_diff(deadline, time.ticks_ms()) > 0:
                self._send_command(bytes([CMD_GEN_IMG]))
                code, _ = self._read_ack(timeout_ms=400)
                if code == ACK_OK:
                    self._send_command(bytes([CMD_IMG2TZ, buffer_id]))
                    c2, _ = self._read_ack(timeout_ms=700)
                    return c2 == ACK_OK
                time.sleep_ms(120)
            return False

        _notify("ENROL SLOT #{}".format(slot_id), "PLACE FINGER 1/2")
        if not _wait_capture(1):
            return False, "First finger capture timed out"

        # Refuse a finger that is already stored in a different slot.
        self._send_command(bytes([CMD_SEARCH, 0x01]) + struct.pack(">HH", 0x0000, 0x03E8))
        code, data = self._read_ack(timeout_ms=900)
        if code == ACK_OK and len(data) >= 4:
            found = struct.unpack(">H", data[:2])[0]
            if found != int(slot_id):
                return False, "Finger already enrolled in slot #{}".format(found)
        elif code != ACK_NOT_FOUND:
            return False, "Could not check for duplicate finger"

        _notify("REMOVE FINGER", "PLEASE WAIT...")
        time.sleep_ms(1500)

        _notify("ENROL SLOT #{}".format(slot_id), "PLACE FINGER 2/2")
        if not _wait_capture(2):
            return False, "Second finger capture timed out"

        self._send_command(bytes([CMD_REG_MODEL]))
        code, _ = self._read_ack(timeout_ms=800)
        if code != ACK_OK:
            return False, "Finger scans did not match"

        self._send_command(bytes([CMD_STORE, 0x01]) + struct.pack(">H", int(slot_id)))
        code, _ = self._read_ack(timeout_ms=800)
        if code != ACK_OK:
            return False, "Failed to store template in R307 slot"

        logger.info("R307", "Enrolled locally at slot #{}".format(slot_id))
        return True, "Enrolled in slot #{}".format(slot_id)

    def delete_slot(self, slot_id):
        if not self.uart:
            return False
        self._send_command(bytes([CMD_DELETE]) + struct.pack(">HH", int(slot_id), 1))
        code, _ = self._read_ack()
        return code == ACK_OK
