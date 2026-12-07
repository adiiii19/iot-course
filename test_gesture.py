# STEP 2 - gesture detection with the real gyro. Run on the Pico in Thonny.
# Needs on the Pico: config.py, gyro.py, gesture.py
#
# Make moves and check that each one is detected once and correctly.
# At the end (Ctrl+C) a summary is printed. Tune config.py if needed:
#  - a move is not detected        -> lower TURN_THRESHOLD_DPS
#  - moves detected for no reason  -> raise TURN_THRESHOLD_DPS
#  - the return movement is detected -> raise RETURN_IGNORE_MS
#  - one move is detected twice    -> raise GESTURE_COOLDOWN_MS
import time
import config
import gyro
from gesture import GestureDetector

g = gyro.create()
print("Calibrating, keep the sensor still...")
g.calibrate(config.CALIBRATION_SAMPLES)
det = GestureDetector.from_config()
print("Ready. Make moves: LEFT, RIGHT, FORWARD. Ctrl+C to stop.")

period = 1000 // config.GYRO_RATE_HZ
peak = [0.0, 0.0, 0.0]
peak_t = time.ticks_ms()
counts = {"LEFT": 0, "RIGHT": 0, "FORWARD": 0}

try:
    while True:
        v = g.read()
        now = time.ticks_ms()
        if time.ticks_diff(now, peak_t) > 2000:     # forget old peaks
            peak = [0.0, 0.0, 0.0]
            peak_t = now
        for i in range(3):
            if abs(v[i]) > abs(peak[i]):
                peak[i] = v[i]
        move = det.update(v, now)
        if move:
            counts[move] += 1
            print("%-8s  peaks x:%6.0f y:%6.0f z:%6.0f" % (move, peak[0], peak[1], peak[2]))
            peak = [0.0, 0.0, 0.0]
            peak_t = now
        time.sleep_ms(period)
except KeyboardInterrupt:
    print("Summary:", counts)
