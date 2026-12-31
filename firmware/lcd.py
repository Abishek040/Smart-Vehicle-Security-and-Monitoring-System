"""Non-blocking 16x2 I2C LCD (PCF8574 backpack) driver and message manager.

VOLTAGE WARNING:
  Most 16x2 PCF8574 I2C backpacks run at 5 V and pull SDA/SCL up to 5 V.
  ALWAYS place a bidirectional 3.3 V <-> 5 V logic-level shifter between the
  Pico 2 W GP4/GP5 I2C lines and a 5 V LCD backpack. Do NOT expose Pico GPIO to 5 V.
"""

import time
import logger

MASK_RS = 0x01
MASK_EN = 0x04
BACKLIGHT = 0x08


class I2cLcd16x2:
    def __init__(self, i2c, address=0x27, cols=16, rows=2):
        self.i2c = i2c
        self.address = address
        self.cols = cols
        self.rows = rows
        self.backlight = BACKLIGHT
        self.available = False
        self._last_line1 = ""
        self._last_line2 = ""
        self._temp_until_ms = None

    def init(self):
        if self.i2c is None:
            logger.warn("LCD", "I2C unavailable (host mode).")
            return False
        try:
            time.sleep_ms(50)
            self._write_nibble(0x30)
            time.sleep_ms(5)
            self._write_nibble(0x30)
            time.sleep_ms(1)
            self._write_nibble(0x30)
            self._write_nibble(0x20)  # 4-bit mode

            self._cmd(0x28)  # 4-bit, 2-line, 5x8 font
            self._cmd(0x0C)  # Display ON, cursor OFF
            self._cmd(0x06)  # Entry mode increment
            self.clear()
            self.available = True
            logger.info("LCD", "16x2 LCD initialized at 0x{:02X}.".format(self.address))
            return True
        except Exception as exc:
            logger.error("LCD", "Init failed at 0x{:02X}: {}".format(self.address, exc))
            self.available = False
            return False

    def _write_byte(self, data):
        self.i2c.writeto(self.address, bytes([data | self.backlight]))

    def _write_nibble(self, nibble):
        self._write_byte(nibble | MASK_EN)
        time.sleep_us(500)
        self._write_byte(nibble & ~MASK_EN)
        time.sleep_us(500)

    def _send(self, value, mode=0):
        high = (value & 0xF0) | mode
        low = ((value << 4) & 0xF0) | mode
        self._write_nibble(high)
        self._write_nibble(low)

    def _cmd(self, cmd):
        self._send(cmd, 0)

    def _char(self, ch):
        self._send(ord(ch), MASK_RS)

    def clear(self):
        if not self.available and self.i2c is None:
            return
        self._cmd(0x01)
        time.sleep_ms(2)
        self._last_line1 = ""
        self._last_line2 = ""

    def _fit(self, text):
        s = str(text or "")[:self.cols]
        return s + (" " * (self.cols - len(s)))

    def show(self, line1, line2="", force=False):
        """Write two padded 16-char lines; skips redraw if unchanged."""
        l1 = self._fit(line1)
        l2 = self._fit(line2)
        if not force and l1 == self._last_line1 and l2 == self._last_line2:
            return
        self._last_line1 = l1
        self._last_line2 = l2

        if not self.available:
            logger.info("LCD", "{} | {}".format(l1.strip(), l2.strip()))
            return

        try:
            self._cmd(0x80)  # Row 0
            for ch in l1:
                self._char(ch)
            self._cmd(0xC0)  # Row 1
            for ch in l2:
                self._char(ch)
        except Exception as exc:
            logger.warn("LCD", "Write error: {}".format(exc))

    def show_temporary(self, line1, line2="", duration_ms=2500):
        """Display a transient status without blocking the main event loop."""
        self.show(line1, line2)
        try:
            self._temp_until_ms = time.ticks_add(time.ticks_ms(), duration_ms)
        except AttributeError:
            self._temp_until_ms = None

    def is_showing_temp(self):
        if self._temp_until_ms is None:
            return False
        if time.ticks_diff(self._temp_until_ms, time.ticks_ms()) <= 0:
            self._temp_until_ms = None
            return False
        return True
