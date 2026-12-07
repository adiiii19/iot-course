# STEPS 1-3 TOGETHER without the network. Run on the Pico in Thonny.
# Needs on the Pico: config.py, gyro.py, gesture.py, garage.py, lights.py, door.py
#
# Gyro -> gestures -> state machine -> lights + door. The phone buttons are
# replaced by Thonny's Shell: type a command and press Enter.
#   o = OPEN (phone button)         c = CLOSE
#   l / r / f = simulate move LEFT / RIGHT / FORWARD (works without the gyro too)
#   s = show state
# If no gyro is found, the program runs with keyboard commands only.
import sys
import time
import select
import config
from gesture import GestureDetector
from garage import Garage
from lights import Lights
from door import Door

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio


def log(*args):
    print("[%7d]" % time.ticks_ms(), *args)


class App:
    def __init__(self):
        self.garage = Garage.from_config(time.ticks_ms())
        self.lights = Lights()
        self.door = Door()
        self.detector = GestureDetector.from_config()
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

    def move(self, m):
        log("move:", m)
        self.handle(self.garage.on_move(m, time.ticks_ms()))

    async def gyro_task(self):
        period = 1000 // config.GYRO_RATE_HZ
        while True:
            m = self.detector.update(self.gyro.read(), time.ticks_ms())
            if m:
                self.move(m)
            await asyncio.sleep_ms(period)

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
                    log("state:", self.garage.state, "door open:", self.door.is_open)
            await asyncio.sleep_ms(50)

    async def run(self):
        log("Running. Secret order:", config.SECRET)
        log("Commands: o=OPEN c=CLOSE l/r/f=move s=state")
        asyncio.create_task(self.lights.run())
        asyncio.create_task(self.control_task())
        asyncio.create_task(self.input_task())
        if self.gyro:
            asyncio.create_task(self.gyro_task())
        while True:
            await asyncio.sleep(1)


asyncio.run(App().run())
