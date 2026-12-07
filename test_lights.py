# STEP 3a - lights. Run on the Pico in Thonny.
# Needs on the Pico: config.py, lights.py
# Goes through every state for 2 s each and finally shows the blinking.
try:
    import asyncio
except ImportError:
    import uasyncio as asyncio
from lights import Lights, PATTERNS


async def main():
    lights = Lights()
    asyncio.create_task(lights.run())
    for state in PATTERNS:
        r, y, g, blink = PATTERNS[state]
        print("%-14s red=%d yellow=%d green=%d blinking=%s" % (state, r, y, g, blink))
        lights.show(state)
        await asyncio.sleep(2)
    print("Blinking for 5 s...")
    lights.show("OPEN_TOO_LONG")
    await asyncio.sleep(5)
    lights.show("OFF")
    print("Done")


asyncio.run(main())
