# IoT-course- 2026(University of Oulu)
Gesture-Key Garage Door with Door Monitor

## On the Pico

Copy to the Pico (Thonny: File -> Save as -> Raspberry Pi Pico):
`config.py gyro.py gesture.py garage.py lights.py door.py net.py web.py main.py wifi_secrets.py`
(+ the `tests/test_*.py` you want to run, saved straight to the Pico's root).
`main.py` is the whole system and starts automatically when the Pico gets power.

### Network set-up (once)
1. Make a file `wifi_secrets.py` with your Wi-Fi (2.4 GHz network, e.g. a phone hotspot):
   ```python
   SSID = "your-wifi-name"
   PASSWORD = "your-wifi-password"
   ```
   `wifi_secrets.py` is in `.gitignore`, so the password does not go to GitHub.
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

## Cloud integration
Pico -> MQTT (HiveMQ public broker) -> Node-RED (laptop, `server/flows.json`) -> MongoDB Atlas (free M0 cluster, database `garage`, collection `messages`).
Node-RED adds `kind`, `received_at`, `sent_at` and `latency_ms` (receive time - Pico send time) to every message.
Import `server/flows.json` in Node-RED and set your own Atlas connection string in the mongodb4 client node (not in git).
E-mail alerts: Node-RED sends an e-mail (Gmail SMTP) on `open_too_long` (door open > 5 s) and on 3+ wrong key attempts in a row.

| Test | Where | What it tests | Needs |
|---|---|---|---|
| `tests/test_logic.py` | PC: `python tests/test_logic.py` | gesture detection + state machine with simulated data | - |
| `tests/test_gyro.py` | Pico | gyro readings, axes, peak values | gyro |
| `tests/test_gesture.py` | Pico | are LEFT/RIGHT/FORWARD detected correctly | gyro |
| `tests/test_lights.py` | Pico | every light combination + blinking | LEDs |
| `tests/test_door.py` | Pico | servo open/close, tuning the end positions | servo |
| `main.py` | Pico | the whole system: web page OPEN/CLOSE + MQTT; also Thonny's Shell o/c and moves l/r/f | LEDs + servo (gyro optional) |

Default pins (change in `config.py`): gyro (LSM6DS33, 3V3 power) SDA=GP0 SCL=GP1, LEDs red GP15 /
yellow GP14 / green GP13, servo GP16 (power from VBUS 5V, connect grounds).
