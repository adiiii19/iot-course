# gyro.py - LSM6DS33 gyroscope over I2C + zero-offset calibration
import time

_WHO_AM_I = 0x0F     # LSM6DS33 answers 0x69
_CTRL2_G = 0x11      # gyro speed + range
_CTRL3_C = 0x12      # common settings
_OUTX_L_G = 0x22     # gyro data starts here (6 bytes, little-endian)
_CTRL10_C = 0x19     # gyro axis enable
# range (deg/s) -> (FS_G bits, deg/s per LSB)
_RANGES = {
    250:  (0b00, 0.00875),   # chip's real range is 245
    500:  (0b01, 0.0175),
    1000: (0b10, 0.035),
    2000: (0b11, 0.070),
}


def _s16(lo, hi):
    v = (hi << 8) | lo
    return v - 65536 if v & 0x8000 else v


class LSM6DS33:
    def __init__(self, i2c, addr=0x6A, range_dps=500):
        found = i2c.scan()
        if addr not in found:
            raise OSError("LSM6DS33 not found at address 0x%02X, I2C scan: %s"
                          % (addr, [hex(a) for a in found]))
        self.i2c = i2c
        self.addr = addr
        bits, self.dps_per_lsb = _RANGES[range_dps]
        self._w(_CTRL3_C, 0x01)                 # software reset (clears old settings)
        time.sleep_ms(50)
        self._w(_CTRL3_C, 0x44)                 # BDU=1, auto-increment
        self._w(_CTRL10_C, 0x38)                # gyro X/Y/Z axes ON
        self._w(_CTRL2_G, 0x40 | (bits << 2))   # 104 Hz, gyro ON
        time.sleep_ms(100)
        self.offset = (0.0, 0.0, 0.0)

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    def who_am_i(self):
        return self.i2c.readfrom_mem(self.addr, _WHO_AM_I, 1)[0]

    def read_raw(self):
        d = self.i2c.readfrom_mem(self.addr, _OUTX_L_G, 6)
        return (_s16(d[0], d[1]), _s16(d[2], d[3]), _s16(d[4], d[5]))

    def read(self):
        """Angular rate (deg/s) on axes x, y, z with the zero offset removed."""
        r = self.read_raw()
        s = self.dps_per_lsb
        o = self.offset
        return (r[0] * s - o[0], r[1] * s - o[1], r[2] * s - o[2])

    def calibrate(self, samples=200, delay_ms=5):
        """The sensor must be kept still! Measures the offset seen at rest."""
        sx = sy = sz = 0
        for _ in range(samples):
            r = self.read_raw()
            sx += r[0]
            sy += r[1]
            sz += r[2]
            time.sleep_ms(delay_ms)
        s = self.dps_per_lsb
        self.offset = (sx / samples * s, sy / samples * s, sz / samples * s)
        return self.offset


def create():
    """Create the gyro using the settings in config.py."""
    from machine import I2C, Pin
    import config
    i2c = I2C(config.I2C_ID, sda=Pin(config.I2C_SDA), scl=Pin(config.I2C_SCL),
              freq=config.I2C_FREQ)
    return LSM6DS33(i2c, config.GYRO_ADDR, config.GYRO_RANGE_DPS)

