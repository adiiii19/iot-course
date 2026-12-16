# STEP 3b - servo / door. Run on the Pico in Thonny.
# Needs on the Pico: config.py, door.py
#
# Opens and closes the door 3 times. If the end positions are wrong, try
# e.g.  d.set_us(1200)  in Thonny's REPL after the run and write the good
# values into config.py (SERVO_CLOSED_US, SERVO_OPEN_US). Stay within 500-2500.
try:
    import asyncio
except ImportError:
    import uasyncio as asyncio
from door import Door

d = Door()


async def main():
    for i in range(3):
        print("Opening (%d/3) -> %d us" % (i + 1, d.open_us))
        await d.open()
        await asyncio.sleep(1.5)
        print("Closing -> %d us" % d.closed_us)
        await d.close()
        await asyncio.sleep(1.5)
    print("Done. Try in the REPL: d.set_us(1500)")


asyncio.run(main())
