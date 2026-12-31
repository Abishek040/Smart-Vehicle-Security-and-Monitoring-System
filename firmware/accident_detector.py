"""MPU6500 suspected-impact detector with confirmation window & cooldown.

IMPORTANT:
  Threshold exceedance is strictly reported as `SUSPECTED_IMPACT`, never as a
  proven real-world collision. Supports a manual demonstration button and a
  local cancel button to reduce false alerts.
"""

import time
import logger


class AccidentDetector:
    def __init__(
        self,
        accel_threshold_g=3.0,
        gyro_threshold_dps=250.0,
        confirm_window_s=15,
        cooldown_s=60,
    ):
        self.accel_threshold_g = accel_threshold_g
        self.gyro_threshold_dps = gyro_threshold_dps
        self.confirm_window_s = confirm_window_s
        self.cooldown_s = cooldown_s

        self.pending = False
        self.pending_deadline_ms = 0
        self.pending_sample = None
        self.pending_event_type = "SUSPECTED_IMPACT"
        self._cooldown_until_ms = 0

    def _in_cooldown(self):
        return self._cooldown_until_ms != 0 and time.ticks_diff(self._cooldown_until_ms, time.ticks_ms()) > 0

    def evaluate_sample(self, sample):
        """Return True if a new suspected impact triggers the confirmation window."""
        if sample is None or self.pending or self._in_cooldown():
            return False

        accel_mag = sample.get("acceleration_magnitude", 0.0)
        gyro_mag = sample.get("gyroscope_magnitude", 0.0)
        if accel_mag >= self.accel_threshold_g or gyro_mag >= self.gyro_threshold_dps:
            self._start_pending(sample, "SUSPECTED_IMPACT")
            logger.warn(
                "IMPACT",
                "Suspected impact! A={:.2f}g G={:.1f}dps (confirm window {}s)".format(
                    accel_mag, gyro_mag, self.confirm_window_s
                ),
            )
            return True
        return False

    def trigger_manual_simulation(self, latest_sample=None):
        """Trigger a safe tabletop simulated impact event via push button GP18."""
        if self.pending:
            return False
        sample = latest_sample or {
            "accel_x": 3.2,
            "accel_y": -1.8,
            "accel_z": 2.0,
            "gyro_x": 140.0,
            "gyro_y": -190.0,
            "gyro_z": 80.0,
            "acceleration_magnitude": 4.18,
            "gyroscope_magnitude": 249.2,
        }
        self._start_pending(sample, "MANUAL_SIMULATION")
        logger.info("IMPACT", "Manual simulated impact event started.")
        return True

    def _start_pending(self, sample, event_type):
        self.pending = True
        self.pending_sample = sample
        self.pending_event_type = event_type
        self.pending_deadline_ms = time.ticks_add(time.ticks_ms(), self.confirm_window_s * 1000)

    def cancel_pending(self):
        if not self.pending:
            return False
        self.pending = False
        self.pending_sample = None
        self._cooldown_until_ms = time.ticks_add(time.ticks_ms(), 5000)
        logger.info("IMPACT", "Pending suspected impact cancelled by driver.")
        return True

    def check_confirmation_expired(self):
        """Return (event_type, sample) if confirmation window elapsed without cancel."""
        if not self.pending:
            return None, None
        if time.ticks_diff(time.ticks_ms(), self.pending_deadline_ms) >= 0:
            evt_type = self.pending_event_type
            sample = self.pending_sample
            self.pending = False
            self.pending_sample = None
            self._cooldown_until_ms = time.ticks_add(time.ticks_ms(), self.cooldown_s * 1000)
            return evt_type, sample
        return None, None

    def force_confirm_now(self):
        if not self.pending:
            return None, None
        evt_type = self.pending_event_type
        sample = self.pending_sample
        self.pending = False
        self.pending_sample = None
        self._cooldown_until_ms = time.ticks_add(time.ticks_ms(), self.cooldown_s * 1000)
        return evt_type, sample
