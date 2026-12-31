"""Debounced push-button input manager (active-low with internal pull-ups)."""

import time

try:
    from machine import Pin
except ImportError:
    Pin = None


class _DebouncedButton:
    def __init__(self, pin_num, debounce_ms=60):
        self.pin = Pin(pin_num, Pin.IN, Pin.PULL_UP) if Pin else None
        self.debounce_ms = debounce_ms
        self._last_state = 1
        self._last_change_ms = 0

    def pressed_edge(self):
        if self.pin is None:
            return False
        now = time.ticks_ms()
        raw = self.pin.value()
        if raw != self._last_state and time.ticks_diff(now, self._last_change_ms) >= self.debounce_ms:
            self._last_state = raw
            self._last_change_ms = now
            return raw == 0  # Active-low press
        return False


class ButtonManager:
    """Manages GP17 (Trip/End), GP18 (Confirm/Simulate Impact), GP19 (Cancel)."""

    def __init__(self, trip_pin=17, confirm_pin=18, cancel_pin=19):
        self.btn_trip = _DebouncedButton(trip_pin)
        self.btn_confirm = _DebouncedButton(confirm_pin)
        self.btn_cancel = _DebouncedButton(cancel_pin)

    def poll(self):
        """Return dict of button press edges detected in this loop tick."""
        return {
            "trip": self.btn_trip.pressed_edge(),
            "confirm": self.btn_confirm.pressed_edge(),
            "cancel": self.btn_cancel.pressed_edge(),
        }
