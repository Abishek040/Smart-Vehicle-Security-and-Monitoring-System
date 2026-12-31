"""Dedicated MPU6500 6-axis IMU MicroPython I2C driver.

IMPORTANT:
  This driver is specifically written for the **MPU6500** (WHO_AM_I = 0x70).
  It does NOT assume or use an MPU6050 library (MPU6050 reports WHO_AM_I = 0x68).
  Default I2C address: 0x68 (AD0=GND) or 0x69 (AD0=3.3V).
"""

import math
import struct
import time
import logger

# MPU6500 Register Map
REG_WHO_AM_I = 0x75
MPU6500_WHO_AM_I_EXPECTED = 0x70

REG_PWR_MGMT_1 = 0x6B
REG_SMPLRT_DIV = 0x19
REG_CONFIG = 0x1A
REG_GYRO_CONFIG = 0x1B
REG_ACCEL_CONFIG = 0x1C
REG_ACCEL_CONFIG_2 = 0x1D
REG_ACCEL_XOUT_H = 0x3B  # 14 bytes: accel(6), temp(2), gyro(6)

# Scale sensitivity values
ACCEL_SENS_8G = 4096.0   # LSB/g for +/- 8g full scale (AFS_SEL = 2)
GYRO_SENS_500DPS = 65.5  # LSB/(deg/s) for +/- 500 dps full scale (FS_SEL = 1)


class MPU6500:
    def __init__(self, i2c, address=0x68):
        self.i2c = i2c
        self.address = address
        self.who_am_i = None
        self.available = False
        self.accel_offset = (0.0, 0.0, 0.0)
        self.gyro_offset = (0.0, 0.0, 0.0)

    def _write_reg(self, reg, value):
        self.i2c.writeto_mem(self.address, reg, bytes([value]))

    def _read_reg(self, reg, length=1):
        return self.i2c.readfrom_mem(self.address, reg, length)

    def verify_who_am_i(self):
        raw = self._read_reg(REG_WHO_AM_I, 1)
        self.who_am_i = raw[0]
        if self.who_am_i != MPU6500_WHO_AM_I_EXPECTED:
            logger.error(
                "MPU6500",
                "WHO_AM_I mismatch! Got 0x{:02X}, expected 0x70 (MPU6500). "
                "Verify module is genuine MPU6500 (not MPU6050 0x68).".format(self.who_am_i),
            )
            return False
        logger.info("MPU6500", "Verified WHO_AM_I = 0x70 at I2C addr 0x{:02X}.".format(self.address))
        return True

    def init(self):
        if self.i2c is None:
            logger.warn("MPU6500", "I2C bus unavailable (host mode).")
            return False
        try:
            if not self.verify_who_am_i():
                self.available = False
                return False

            # Wake device & reset clock source to PLL with gyro reference
            self._write_reg(REG_PWR_MGMT_1, 0x01)
            time.sleep_ms(50)

            # DLPF ~41 Hz for gyro (CONFIG=0x03) and accel (ACCEL_CONFIG_2=0x03)
            self._write_reg(REG_CONFIG, 0x03)
            self._write_reg(REG_ACCEL_CONFIG_2, 0x03)
            # Sample rate = 100 Hz (1000 / (1 + 9))
            self._write_reg(REG_SMPLRT_DIV, 0x09)
            # Gyro full-scale +/- 500 deg/s (FS_SEL = 1 -> 0x08)
            self._write_reg(REG_GYRO_CONFIG, 0x08)
            # Accel full-scale +/- 8g (AFS_SEL = 2 -> 0x10)
            self._write_reg(REG_ACCEL_CONFIG, 0x10)
            time.sleep_ms(20)

            self.available = True
            return True
        except Exception as exc:
            logger.error("MPU6500", "Init error: {}".format(exc))
            self.available = False
            return False

    def read_raw(self):
        """Read 14-byte burst (accel XYZ, temp, gyro XYZ) as signed 16-bit values."""
        buf = self._read_reg(REG_ACCEL_XOUT_H, 14)
        ax, ay, az, temp, gx, gy, gz = struct.unpack(">hhhhhhh", buf)
        return ax, ay, az, temp, gx, gy, gz

    def calibrate(self, samples=50):
        """Zero-bias calibration while prototype sits level and stationary."""
        if not self.available:
            return False
        logger.info("MPU6500", "Calibrating ({} samples) — keep prototype still...".format(samples))
        sax = say = saz = sgx = sgy = sgz = 0.0
        for _ in range(samples):
            ax, ay, az, _, gx, gy, gz = self.read_raw()
            sax += ax / ACCEL_SENS_8G
            say += ay / ACCEL_SENS_8G
            saz += az / ACCEL_SENS_8G
            sgx += gx / GYRO_SENS_500DPS
            sgy += gy / GYRO_SENS_500DPS
            sgz += gz / GYRO_SENS_500DPS
            time.sleep_ms(10)

        # Remove only the error in gravity's size, along whatever way it points,
        # so calibration works however the module is mounted.
        mean = (sax / samples, say / samples, saz / samples)
        size = math.sqrt(sum(v * v for v in mean))
        if size < 0.5:
            return False
        self.accel_offset = tuple(v - v / size for v in mean)
        self.gyro_offset = (sgx / samples, sgy / samples, sgz / samples)
        logger.info("MPU6500", "Calibration complete.")
        return True

    def read(self):
        """Return calibrated readings and vector magnitudes."""
        if not self.available:
            return None
        ax_r, ay_r, az_r, _, gx_r, gy_r, gz_r = self.read_raw()
        ax = (ax_r / ACCEL_SENS_8G) - self.accel_offset[0]
        ay = (ay_r / ACCEL_SENS_8G) - self.accel_offset[1]
        az = (az_r / ACCEL_SENS_8G) - self.accel_offset[2]
        gx = (gx_r / GYRO_SENS_500DPS) - self.gyro_offset[0]
        gy = (gy_r / GYRO_SENS_500DPS) - self.gyro_offset[1]
        gz = (gz_r / GYRO_SENS_500DPS) - self.gyro_offset[2]

        accel_mag = math.sqrt(ax * ax + ay * ay + az * az)
        gyro_mag = math.sqrt(gx * gx + gy * gy + gz * gz)
        return {
            "accel_x": round(ax, 3),
            "accel_y": round(ay, 3),
            "accel_z": round(az, 3),
            "gyro_x": round(gx, 2),
            "gyro_y": round(gy, 2),
            "gyro_z": round(gz, 2),
            "acceleration_magnitude": round(accel_mag, 3),
            "gyroscope_magnitude": round(gyro_mag, 2),
        }
