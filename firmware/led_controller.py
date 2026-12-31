"""Green/Red status LEDs and tabletop simulated lock/unlock output controller.

SAFETY NOTE:
  `LOCK_OUTPUT_PIN` (GP20) is strictly for a low-voltage LED indicator or small
  demonstration servo (e.g. SG90 powered from an external 5 V supply with common
  ground). NEVER connect this GPIO to motorcycle ignition, immobilizer, starter,
  or braking electronics.
"""

import logger

try:
    from machine import PWM, Pin
except ImportError:
    Pin = None
    PWM = None


class LedController:
    def __init__(
        self,
        green_pin=14,
        red_pin=15,
        lock_pin=20,
        lock_mode="LED",
        servo_locked_duty=1638,
        servo_unlocked_duty=4915,
    ):
        self.lock_mode = lock_mode.upper()
        self.servo_locked_duty = servo_locked_duty
        self.servo_unlocked_duty = servo_unlocked_duty
        self.is_unlocked = False

        if Pin:
            self.green = Pin(green_pin, Pin.OUT)
            self.red = Pin(red_pin, Pin.OUT)
            if self.lock_mode == "SERVO" and PWM:
                self.lock_out = PWM(Pin(lock_pin))
                self.lock_out.freq(50)
            else:
                self.lock_out = Pin(lock_pin, Pin.OUT)
        else:
            self.green = None
            self.red = None
            self.lock_out = None

        self.set_locked()

    def set_green(self, on):
        if self.green:
            self.green.value(1 if on else 0)

    def set_red(self, on):
        if self.red:
            self.red.value(1 if on else 0)

    def set_locked(self):
        self.is_unlocked = False
        self.set_green(False)
        self.set_red(False)
        self._apply_lock_output(False)
        logger.info("LOCK", "Simulated tabletop lock -> LOCKED")

    def set_unlocked(self):
        self.is_unlocked = True
        self.set_green(True)
        self.set_red(False)
        self._apply_lock_output(True)
        logger.info("LOCK", "Simulated tabletop lock -> UNLOCKED (demo LED/servo only)")

    def set_rejected(self):
        self.is_unlocked = False
        self.set_green(False)
        self.set_red(True)
        self._apply_lock_output(False)

    def set_alert(self):
        self.set_red(True)

    def _apply_lock_output(self, unlocked):
        if self.lock_out is None:
            return
        if self.lock_mode == "SERVO":
            self.lock_out.duty_u16(self.servo_unlocked_duty if unlocked else self.servo_locked_duty)
        else:
            self.lock_out.value(1 if unlocked else 0)
