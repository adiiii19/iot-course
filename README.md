# iot-course
Smart garage door lock system

## (no network)

Copy to the Pico (Thonny: File -> Save as -> Raspberry Pi Pico):
`config.py gyro.py gesture.py garage.py lights.py door.py` + the `test_*.py` you want to run.

| Test | Where | What it tests | Needs |
|---|---|---|---|
| `tests/test_logic.py` | PC: `python tests/test_logic.py` | gesture detection + state machine with simulated data | - |
| `test_gyro.py` | Pico | gyro readings, axes, peak values | gyro |
| `test_gesture.py` | Pico | are LEFT/RIGHT/FORWARD detected correctly | gyro |
| `test_lights.py` | Pico | every light combination + blinking | LEDs |
| `test_door.py` | Pico | servo open/close, tuning the end positions | servo |
| `test_offline.py` | Pico | everything together, OPEN/CLOSE from Thonny's Shell (o/c), moves also from the keyboard (l/r/f) | LEDs + servo (gyro optional) |

Default pins (change in `config.py`): gyro (LSM6DS33, 3V3 power) SDA=GP0 SCL=GP1, LEDs red GP15 /
yellow GP14 / green GP13, servo GP16 (power from VBUS 5V, connect grounds).
