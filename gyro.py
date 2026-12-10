# gyro.py - LSM6DS33 gyroscope over I2C + zero-offset calibration
# (Pololu LSM6DS33 board: I2C address 0x6B, or 0x6A if SA0 is tied to GND)
import time

_WHO_AM_I = 0x0F      # should read 0x69
_CTRL2_G = 0x11       # gyro data rate + full scale
_CTRL3_C = 0x12       # BDU, auto-increment, software reset
_OUTX_L_G = 0x22      # 6 bytes: x, y, z, low byte first

_WHO_AM_I_VALUE = 0x69
_ODR_104HZ = 0x40     # gyro output data rate 104 Hz (we read at ~50 Hz)

# full scale (deg/s) -> (CTRL2_G bits, sensitivity in mdps per LSB)
_RANGES = {
    125: (0x02, 4.375),
    245: (0x00, 8.75),
    500: (0x04, 17.5),
    1000: (0x08, 35.0),
    2000: (0x0C, 70.0),
}


def _s16(lo, hi):
    v = (hi << 8) | lo
    return v - 65536 if v & 0x8000 else v


class LSM6DS33:
    def __init__(self, i2c, addr=0x6B, range_dps=500):
        found = i2c.scan()
        if addr not in found:
            raise OSError("LSM6DS33 not found at address 0x%02X, I2C scan: %s"
                          % (addr, [hex(a) for a in found]))
        if range_dps not in _RANGES:
            raise ValueError("GYRO_RANGE_DPS must be one of %s" % sorted(_RANGES))
        self.i2c = i2c
        self.addr = addr
        self._w(_CTRL3_C, 0x01)       # software reset
        time.sleep_ms(20)
        self._w(_CTRL3_C, 0x44)       # BDU=1 (x/y/z from the same sample), IF_INC=1
        bits, mdps = _RANGES[range_dps]
        self._w(_CTRL2_G, _ODR_104HZ | bits)   # gyro on (starts powered down)
        time.sleep_ms(100)            # gyro turn-on time
        self.lsb_per_dps = 1000.0 / mdps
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
        s = self.lsb_per_dps
        o = self.offset
        return (r[0] / s - o[0], r[1] / s - o[1], r[2] / s - o[2])

    def calibrate(self, samples=200, delay_ms=10):
        """The sensor must be kept still! Measures the offset seen at rest."""
        sx = sy = sz = 0
        for _ in range(samples):
            r = self.read_raw()
            sx += r[0]
            sy += r[1]
            sz += r[2]
            time.sleep_ms(delay_ms)   # >= 1 sample period (104 Hz ~ 9.6 ms)
        s = self.lsb_per_dps
        self.offset = (sx / samples / s, sy / samples / s, sz / samples / s)
        return self.offset


def create():
    """Create the gyro using the settings in config.py."""
    from machine import I2C, Pin
    import config
    i2c = I2C(config.I2C_ID, sda=Pin(config.I2C_SDA), scl=Pin(config.I2C_SCL),
              freq=config.I2C_FREQ)
    return LSM6DS33(i2c, config.GYRO_ADDR, config.GYRO_RANGE_DPS)
