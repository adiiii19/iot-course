# gyro.py - MPU6050 gyroscope over I2C + zero-offset calibration
import time

_PWR_MGMT_1 = 0x6B
_SMPLRT_DIV = 0x19
_CONFIG = 0x1A
_GYRO_CONFIG = 0x1B
_GYRO_XOUT_H = 0x43
_WHO_AM_I = 0x75

_RANGES = {250: 0, 500: 1, 1000: 2, 2000: 3}


def _s16(hi, lo):
    v = (hi << 8) | lo
    return v - 65536 if v & 0x8000 else v


class MPU6050:
    def __init__(self, i2c, addr=0x68, range_dps=500):
        found = i2c.scan()
        if addr not in found:
            raise OSError("MPU6050 not found at address 0x%02X, I2C scan: %s"
                          % (addr, [hex(a) for a in found]))
        self.i2c = i2c
        self.addr = addr
        self._w(_PWR_MGMT_1, 0x00)    # wake up (starts in sleep mode)
        time.sleep_ms(100)
        self._w(_CONFIG, 0x03)        # low-pass filter ~44 Hz, reduces noise
        self._w(_SMPLRT_DIV, 0x07)
        sel = _RANGES[range_dps]
        self._w(_GYRO_CONFIG, sel << 3)
        self.lsb_per_dps = 131.0 / (1 << sel)
        self.offset = (0.0, 0.0, 0.0)

    def _w(self, reg, val):
        self.i2c.writeto_mem(self.addr, reg, bytes([val]))

    def who_am_i(self):
        return self.i2c.readfrom_mem(self.addr, _WHO_AM_I, 1)[0]

    def read_raw(self):
        d = self.i2c.readfrom_mem(self.addr, _GYRO_XOUT_H, 6)
        return (_s16(d[0], d[1]), _s16(d[2], d[3]), _s16(d[4], d[5]))

    def read(self):
        """Angular rate (deg/s) on axes x, y, z with the zero offset removed."""
        r = self.read_raw()
        s = self.lsb_per_dps
        o = self.offset
        return (r[0] / s - o[0], r[1] / s - o[1], r[2] / s - o[2])

    def calibrate(self, samples=200, delay_ms=5):
        """The sensor must be kept still! Measures the offset seen at rest."""
        sx = sy = sz = 0
        for _ in range(samples):
            r = self.read_raw()
            sx += r[0]
            sy += r[1]
            sz += r[2]
            time.sleep_ms(delay_ms)
        s = self.lsb_per_dps
        self.offset = (sx / samples / s, sy / samples / s, sz / samples / s)
        return self.offset


def create():
    """Create the gyro using the settings in config.py."""
    from machine import I2C, Pin
    import config
    i2c = I2C(config.I2C_ID, sda=Pin(config.I2C_SDA), scl=Pin(config.I2C_SCL),
              freq=config.I2C_FREQ)
    return MPU6050(i2c, config.MPU_ADDR, config.GYRO_RANGE_DPS)
