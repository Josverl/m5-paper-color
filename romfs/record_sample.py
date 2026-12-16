# SPDX-License-Identifier: MIT

"""Display a sensor sample; press B to append it to an explicitly chosen SD log."""

import asyncio
import os
import time

import papercolor
from dashboard import draw_status
from machine import Pin
from papercolor_buttons import PRESS, Button
from papercolor_framebuf import Canvas
from papercolor_sd import PaperColorSD
from papercolor_sleep import prepare
from rx8130 import RX8130
from sht4x import SHT4X


async def main(path):
    """Return (CSV record, panel_was_busy); timeout/cancellation safely drain work."""
    if not path.startswith("/sd/"):
        raise ValueError("choose a log path under /sd/")
    storage = PaperColorSD(papercolor.power(), papercolor.spi())
    button = Button(Pin(papercolor.BUTTON_B, Pin.IN, Pin.PULL_UP), name="B")
    canvas = None
    try:
        temperature, humidity = SHT4X(papercolor.i2c()).measure()
        when = RX8130(papercolor.i2c()).datetime()
        record = f"{when[0]:04d}-{when[1]:02d}-{when[2]:02d}T{when[4]:02d}:{when[5]:02d}:{when[6]:02d},{temperature:.2f},{humidity:.2f}\n"
        canvas = Canvas()
        draw_status(canvas, temperature, humidity, when, "B: SAVE SAMPLE TO SD")
        canvas.show()
        storage.open()
        storage.mount()
        print("Press/release B within 45 seconds to save the displayed sample")
        started = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), started) < 45000:
            button.update()
            while True:
                event = button.pop_event()
                if event is None:
                    break
                if event == PRESS:
                    busy = canvas.busy()
                    with open(path, "a") as log:  # noqa: ASYNC230 - MicroPython VFS is synchronous.
                        written = log.write(record)
                        if written != len(record):
                            raise OSError("incomplete sample write")
                    os.sync()
                    print("sample saved; panel BUSY at button event:", busy)
                    return record, busy
            await asyncio.sleep_ms(5)
        raise OSError(116, "no B press within 45 seconds")
    finally:
        await prepare(canvas, (button, storage))
