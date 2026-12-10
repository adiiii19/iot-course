# config.py - all tunable values in one place

# ---------- Pins (change to match your wiring) ----------
I2C_ID = 0
I2C_SDA = 0          # GP0
I2C_SCL = 1          # GP1
I2C_FREQ = 400_000
GYRO_ADDR = 0x6B     # LSM6DS33: 0x6B (Pololu default), 0x6A if SA0 is tied to GND

LED_RED = 15         # GP15
LED_YELLOW = 14      # GP14
LED_GREEN = 13       # GP13

SERVO_PIN = 16       # GP16 (power the servo from VBUS 5V, connect grounds!)
SERVO_CLOSED_US = 1000   # pulse width when the door is closed (microseconds)
SERVO_OPEN_US = 2000     # pulse width when the door is open
SERVO_STEP_US = 20       # movement per step
SERVO_STEP_MS = 15       # pause between steps -> bigger = slower door

# ---------- Gyro ----------
GYRO_RANGE_DPS = 500     # 125 / 245 / 500 / 1000 / 2000
GYRO_RATE_HZ = 50        # readings per second
CALIBRATION_SAMPLES = 200

# ---------- Gestures (tune with test_gyro.py / test_gesture.py) ----------
SECRET = ("LEFT", "RIGHT", "FORWARD")
TURN_THRESHOLD_DPS = 150   # a turn faster than this = a move
RELEASE_DPS = 40           # when all axes are below this, the sensor is "at rest"
GESTURE_COOLDOWN_MS = 300  # minimum time between two moves
RETURN_IGNORE_MS = 800     # an opposite turn this soon = hand returning, ignored

# Axes: 0 = x, 1 = y, 2 = z. Find out with test_gyro.py which axis reacts.
AXIS_TURN = 2              # left/right turn
SIGN_LEFT = 1              # 1 if a left turn gives a positive value, otherwise -1
AXIS_FORWARD = 0           # forward tilt
SIGN_FORWARD = 1           # 1 if a forward tilt gives a positive value, otherwise -1

# ---------- Timers ----------
MOVE_TIMEOUT_MS = 5000      # too long a pause between moves -> back to locked
UNLOCK_TIMEOUT_MS = 30000   # unlocked but door never opened -> lock again
OPEN_TOO_LONG_MS = 20000    # door open too long -> red light blinks
BLINK_MS = 300              # blink rate
