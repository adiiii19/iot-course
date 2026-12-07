# lights.py - red, yellow and green LED + blinking (Table 2)
from machine import Pin
import config

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio

# state -> (red, yellow, green, red blinking?)
PATTERNS = {
    "LOCKED":        (1, 0, 0, False),
    "WAITING":       (0, 1, 0, False),
    "MOVING":        (0, 1, 0, False),   # door is moving
    "UNLOCKED":      (0, 0, 1, False),
    "OPEN":          (0, 0, 1, False),
    "OPEN_TOO_LONG": (1, 0, 0, True),
    "OFF":           (0, 0, 0, False),
}


class Lights:
    def __init__(self, red=config.LED_RED, yellow=config.LED_YELLOW, green=config.LED_GREEN):
        self.red = Pin(red, Pin.OUT)
        self.yellow = Pin(yellow, Pin.OUT)
        self.green = Pin(green, Pin.OUT)
        self.blinking = False
        self.show("OFF")

    def show(self, state):
        r, y, g, blink = PATTERNS[state]
        self.red.value(r)
        self.yellow.value(y)
        self.green.value(g)
        self.blinking = blink

    async def run(self, period_ms=config.BLINK_MS):
        """Background task: blinks the red LED while blinking is on."""
        while True:
            if self.blinking:
                self.red.toggle()
            await asyncio.sleep_ms(period_ms)
