"""Non-blocking active buzzer controller driven through an NPN transistor stage."""

import time

try:
    from machine import Pin
except ImportError:
    Pin = None


class Buzzer:
    """Plays beep patterns using non-blocking ticks_ms() state transitions.

    Always drive the active buzzer via an NPN transistor (e.g. 2N2222 / S8050)
    with a 1 kOhm base resistor from GP16. Do not wire a high-current buzzer
    directly to a Pico 2 W GPIO pin.
    """

    def __init__(self, pin=16):
        self.pin = Pin(pin, Pin.OUT) if Pin else None
        if self.pin:
            self.pin.value(0)
        self._steps = []  # list of (is_on: bool, duration_ms: int)
        self._next_change_ms = 0

    def _start_pattern(self, steps):
        self._steps = list(steps)
        self._advance()

    def _advance(self):
        if not self._steps:
            if self.pin:
                self.pin.value(0)
            self._next_change_ms = 0
            return
        is_on, dur_ms = self._steps.pop(0)
        if self.pin:
            self.pin.value(1 if is_on else 0)
        self._next_change_ms = time.ticks_add(time.ticks_ms(), dur_ms)

    def beep_success(self):
        """Short confirmation beep for verified driver."""
        self._start_pattern([(True, 160), (False, 80)])

    def beep_reject(self):
        """Repeated short warning beeps for denied authentication / licence."""
        self._start_pattern([(True, 120), (False, 100), (True, 120), (False, 100), (True, 120)])

    def beep_alert(self):
        """Distinct urgent alert pattern for suspected impact event."""
        self._start_pattern([
            (True, 350), (False, 120),
            (True, 350), (False, 120),
            (True, 500), (False, 150),
        ])

    def stop(self):
        self._steps = []
        if self.pin:
            self.pin.value(0)
        self._next_change_ms = 0

    def tick(self):
        if self._next_change_ms and time.ticks_diff(time.ticks_ms(), self._next_change_ms) >= 0:
            self._advance()
