# STEP 1 - reading the gyro. Run on the Pico in Thonny (F5).
# Needs on the Pico: config.py, gyro.py
#
# MODE = "live"  -> prints x/y/z continuously (Thonny: View -> Plotter draws the curves)
# MODE = "csv"   -> lines "ms,x,y,z" to copy and save (for choosing thresholds)
# MODE = "peaks" -> prints the largest value per axis every second
#
# Use this to: 1) see which axis reacts to a left/right turn and which to a
# forward tilt, and with which sign -> config.AXIS_*, SIGN_*
# 2) see how big the peaks of a quick move are -> TURN_THRESHOLD_DPS
import time
import config
import gyro

MODE = "live"

g = gyro.create()
print("WHO_AM_I = 0x%02X (genuine MPU6050: 0x68, clones may differ)" % g.who_am_i())
print("Calibrating, keep the sensor still...")
print("Zero offset deg/s: x=%.2f y=%.2f z=%.2f" % g.calibrate(config.CALIBRATION_SAMPLES))

period = 1000 // config.GYRO_RATE_HZ
t0 = time.ticks_ms()
peak = [0.0, 0.0, 0.0]
last_print = t0

if MODE == "csv":
    print("ms,x,y,z")

while True:
    x, y, z = g.read()
    now = time.ticks_ms()
    if MODE == "live":
        print("x:", round(x), "y:", round(y), "z:", round(z))
    elif MODE == "csv":
        print("%d,%.1f,%.1f,%.1f" % (time.ticks_diff(now, t0), x, y, z))
    else:
        for i, v in enumerate((x, y, z)):
            if abs(v) > abs(peak[i]):
                peak[i] = v
        if time.ticks_diff(now, last_print) >= 1000:
            print("peaks  x:%7.1f  y:%7.1f  z:%7.1f" % tuple(peak))
            peak = [0.0, 0.0, 0.0]
            last_print = now
    time.sleep_ms(period)
