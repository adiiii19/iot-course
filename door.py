# door.py - servo-driven garage door
from machine import Pin, PWM
import config

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio

_PERIOD_US = 20000   # 50 Hz


class Door:
    def __init__(self, pin=config.SERVO_PIN, closed_us=config.SERVO_CLOSED_US,
                 open_us=config.SERVO_OPEN_US):
        self.pwm = PWM(Pin(pin))
        self.pwm.freq(50)
        self.closed_us = closed_us
        self.open_us = open_us
        self.pos_us = closed_us
        self.set_us(closed_us)
        self.is_open = False

    def set_us(self, us):
        """Set the servo to a pulse width immediately (for testing and calibration)."""
        self.pwm.duty_u16(int(us * 65535 // _PERIOD_US))
        self.pos_us = us

    def relax(self):
        """Stop the pulses -> servo stops buzzing in place (holding force drops)."""
        self.pwm.duty_u16(0)

    async def move_to(self, target_us, step_us=config.SERVO_STEP_US,
                      step_ms=config.SERVO_STEP_MS):
        """Move smoothly step by step; other tasks keep running in between."""
        step = step_us if target_us > self.pos_us else -step_us
        while abs(target_us - self.pos_us) > step_us:
            self.set_us(self.pos_us + step)
            await asyncio.sleep_ms(step_ms)
        self.set_us(target_us)

    async def open(self):
        await self.move_to(self.open_us)
        self.is_open = True

    async def close(self):
        await self.move_to(self.closed_us)
        self.is_open = False
