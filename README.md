# iot-course
Smart garage door lock system

## On the Pico

Copy to the Pico (Thonny: File -> Save as -> Raspberry Pi Pico):
`config.py gyro.py gesture.py garage.py lights.py door.py net.py web.py main.py wifi_secrets.py`
(+ the `test_*.py` you want to run).
`main.py` is the whole system and starts automatically when the Pico gets power.

### Network set-up (once)
1. Copy `wifi_secrets_example.py` -> `wifi_secrets.py` and write your Wi-Fi name and password in it
   (2.4 GHz network, e.g. a phone hotspot). `wifi_secrets.py` is not saved to git.
2. Install MQTT on the Pico: Thonny -> Tools -> Manage packages -> search `micropython-umqtt.simple` -> Install.
3. Run `main.py`. The Shell prints `Phone: ... open http://192.168.x.x` -> open it on a phone in the same Wi-Fi.
   If the Wi-Fi fails, the Pico makes its own network `GarageDemo` (web page works, MQTT does not).

### Watching the MQTT messages
Broker: public HiveMQ (`broker.hivemq.com:1883`, anyone can read it, nothing secret is sent).
Open https://www.hivemq.com/demos/websocket-client/ -> Connect -> Add New Topic Subscription:
`iotcourse-garage-7f3k/#`. Topics: `<topic>/event` (events) and `<topic>/raw` (gyro readings,
only when `MQTT_SCENARIO = "B"` in `config.py`). Every message has `seq` (running number) and
`t` (send time, Unix ms) for the throughput / latency measurements.
In Thonny's Shell, `s` + Enter shows how many messages were sent, queued and dropped.

| Test | Where | What it tests | Needs |
|---|---|---|---|
| `tests/test_logic.py` | PC: `python tests/test_logic.py` | gesture detection + state machine with simulated data | - |
| `test_gyro.py` | Pico | gyro readings, axes, peak values | gyro |
| `test_gesture.py` | Pico | are LEFT/RIGHT/FORWARD detected correctly | gyro |
| `test_lights.py` | Pico | every light combination + blinking | LEDs |
| `test_door.py` | Pico | servo open/close, tuning the end positions | servo |
| `main.py` | Pico | the whole system: web page OPEN/CLOSE + MQTT; also Thonny's Shell o/c and moves l/r/f | LEDs + servo (gyro optional) |

Default pins (change in `config.py`): gyro (LSM6DS33, 3V3 power) SDA=GP0 SCL=GP1, LEDs red GP15 /
yellow GP14 / green GP13, servo GP16 (power from VBUS 5V, connect grounds).
