# main.py - THE WHOLE SYSTEM: gyro key + lights + servo door + Wi-Fi.
# Needs on the Pico: config.py, gyro.py, gesture.py, garage.py, lights.py, door.py,
#                    net.py, web.py, wifi_secrets.py (+ the umqtt.simple package)
# Saved on the Pico as main.py it starts automatically at power-on; in Thonny
# you can also run it with F5.
#
# Gyro -> gestures -> state machine -> lights + door.
# Phone: open the address printed at start-up -> OPEN / CLOSE buttons + warning.
# Server: every event is sent over MQTT (config.MQTT_BROKER / MQTT_TOPIC).
# If the Wi-Fi fails the Pico makes its own network (config.AP_NAME), web page only.
#
# Thonny's Shell still works too: type a command and press Enter.
#   o = OPEN   c = CLOSE   l / r / f = move LEFT / RIGHT / FORWARD   s = state
# If no gyro is found, the program runs with the web page and keyboard only.
import sys
import time
import select
import _thread
import config
import net
import web
from gesture import GestureDetector
from garage import Garage, OPEN_TOO_LONG
from lights import Lights
from door import Door

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio


def log(*args):
    print("[%7d]" % time.ticks_ms(), *args)


# event -> text on the phone's web page
MESSAGES = {
    "move_ok": "Move received...",
    "unlocked": "Unlocked! You can open the door.",
    "wrong_key": "Wrong key. Locked.",
    "move_timeout": "Too long a pause. Locked.",
    "open_denied": "Locked. Do the secret moves first.",
    "opened": "Door is opening.",
    "closed": "Door closed and locked.",
    "locked": "Locked again.",
    "relocked": "Door was not opened in time. Locked again.",
    "open_too_long": "The door has been open too long!",
}


class App:
    def __init__(self):
        self.garage = Garage.from_config(time.ticks_ms())
        self.lights = Lights()
        self.door = Door()
        self.detector = GestureDetector.from_config()
        self.mqtt = net.Mqtt()
        self.msg = "Locked. Do the secret moves."
        self._lock = _thread.allocate_lock()
        self._moves_in = []     # moves found by the gyro thread (core 1)
        self._raw_in = []       # gyro readings for MQTT scenario B
        self.gyro = None
        try:
            import gyro
            self.gyro = gyro.create()
            log("Calibrating gyro, keep it still...")
            self.gyro.calibrate(config.CALIBRATION_SAMPLES)
        except OSError as e:
            log("Gyro not used:", e)

    def handle(self, events):
        for e in events:
            log("event:", e, "-> state", self.garage.state,
                "| progress %d/%d | wrong tries %d"
                % (self.garage.progress, len(self.garage.secret), self.garage.wrong_tries))
            self.msg = MESSAGES.get(e, e)
            self.mqtt.publish("event", {"event": e, "state": self.garage.state,
                                        "wrong_tries": self.garage.wrong_tries})

    def move(self, m):
        log("move:", m)
        self.handle(self.garage.on_move(m, time.ticks_ms()))

    # ----- phone buttons (web.py calls these) -----
    def web_open(self):
        log("web OPEN")
        self.handle(self.garage.on_open(time.ticks_ms()))

    def web_close(self):
        log("web CLOSE")
        self.handle(self.garage.on_close(time.ticks_ms()))

    def status(self):
        return {"state": self.garage.state, "door_open": self.door.is_open,
                "warn": self.garage.state == OPEN_TOO_LONG, "msg": self.msg,
                "wrong_tries": self.garage.wrong_tries}

    # ----- tasks -----
    def gyro_thread(self):
        """Runs on the Pico's 2nd core: reads the gyro and finds the moves.
        The network can never pause this, even when MQTT is slow."""
        period = 1000 // config.GYRO_RATE_HZ
        raw = config.MQTT_SCENARIO == "B"
        while True:
            t0 = time.ticks_ms()
            try:
                r = self.gyro.read()
            except OSError as e:
                print("gyro read error:", e)
                time.sleep_ms(500)
                continue
            m = self.detector.update(r, t0)
            if m or raw:
                self._lock.acquire()
                if m:
                    self._moves_in.append(m)
                if raw and len(self._raw_in) < 100:
                    self._raw_in.append(r)
                self._lock.release()
            wait = period - time.ticks_diff(time.ticks_ms(), t0)
            if wait > 0:
                time.sleep_ms(wait)

    async def gyro_task(self):
        """Core 0: takes the moves from the gyro thread to the state machine."""
        while True:
            if self._moves_in or self._raw_in:
                self._lock.acquire()
                moves, self._moves_in = self._moves_in, []
                raws, self._raw_in = self._raw_in, []
                self._lock.release()
                for m in moves:
                    self.move(m)
                for r in raws:      # scenario B: every reading goes to the server too
                    self.mqtt.publish("raw", {"x": round(r[0], 1), "y": round(r[1], 1),
                                              "z": round(r[2], 1)})
            await asyncio.sleep_ms(20)

    async def control_task(self):
        """The only place that moves the door and changes lights -> no overlaps."""
        shown = None
        while True:
            self.handle(self.garage.tick(time.ticks_ms()))
            want_open = self.garage.is_door_open()
            if want_open != self.door.is_open:
                self.lights.show("MOVING")
                log("door", "opening" if want_open else "closing")
                if want_open:
                    await self.door.open()
                else:
                    await self.door.close()
                shown = None
            if self.garage.state != shown:
                shown = self.garage.state
                self.lights.show(shown)
            await asyncio.sleep_ms(100)

    async def input_task(self):
        poll = select.poll()
        poll.register(sys.stdin, select.POLLIN)
        moves = {"l": "LEFT", "r": "RIGHT", "f": "FORWARD"}
        while True:
            while poll.poll(0):
                ch = sys.stdin.read(1).lower()
                now = time.ticks_ms()
                if ch == "o":
                    log("command OPEN")
                    self.handle(self.garage.on_open(now))
                elif ch == "c":
                    log("command CLOSE")
                    self.handle(self.garage.on_close(now))
                elif ch in moves:
                    self.move(moves[ch])
                elif ch == "s":
                    log("state:", self.garage.state, "door open:", self.door.is_open,
                        "| mqtt sent %d, queued %d, dropped %d"
                        % (self.mqtt.sent, len(self.mqtt.queue), self.mqtt.dropped))
            await asyncio.sleep_ms(50)

    def start_network(self):
        """Wi-Fi -> clock -> MQTT. If the Wi-Fi fails: own network, web page only."""
        self.lights.show("WAITING")          # yellow while connecting
        ip = net.connect_wifi()
        if ip:
            if not net.sync_time():
                log("Clock not set -> message times are 0")
            self.mqtt.start()
            log("Phone: join the same Wi-Fi and open  http://%s" % ip)
        else:
            ip = net.start_access_point()
            log("Phone: join Wi-Fi '%s' (password %s) and open  http://%s"
                % (config.AP_NAME, config.AP_PASSWORD, ip))
        self.lights.show("OFF")

    async def run(self):
        try:
            self.start_network()
            await web.serve(self)
        except Exception as e:
            log("Network not used:", e)
        log("Running. Secret order:", config.SECRET, "| MQTT scenario", config.MQTT_SCENARIO)
        log("Commands: o=OPEN c=CLOSE l/r/f=move s=state")
        self.mqtt.publish("event", {"event": "boot", "state": self.garage.state,
                                    "wrong_tries": 0})
        asyncio.create_task(self.lights.run())
        asyncio.create_task(self.control_task())
        asyncio.create_task(self.input_task())
        asyncio.create_task(self.mqtt.run())
        if self.gyro:
            _thread.start_new_thread(self.gyro_thread, ())
            asyncio.create_task(self.gyro_task())
        while True:
            await asyncio.sleep(1)


asyncio.run(App().run())
