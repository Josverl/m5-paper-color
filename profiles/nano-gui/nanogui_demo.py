# SPDX-License-Identifier: MIT

"""Explicit two-page nano-gui example using the existing button event owner."""

import asyncio

import nanogui_font
import papercolor
from color_setup import SSD
from gui.core.nanogui import refresh
from gui.core.writer import CWriter
from gui.widgets.label import Label
from gui.widgets.meter import Meter
from papercolor_buttons import PRESS, Buttons
from papercolor_framebuf import BLACK, BLUE, GREEN, RED, WHITE, YELLOW
from rx8130 import RX8130
from sht4x import SHT4X


def draw_page(canvas, page, temperature, humidity, when):
    canvas.fill(WHITE)
    writer = CWriter(canvas, nanogui_font, BLACK, WHITE, verbose=False)
    Label(writer, 16, 16, "NANO-GUI: SENSORS" if page == 0 else "NANO-GUI: CLOCK", fgcolor=BLUE)
    if page == 0:
        Label(writer, 48, 16, f"TEMPERATURE {temperature:.1f} C", fgcolor=RED)
        Label(writer, 72, 16, f"HUMIDITY {humidity:.1f} %")
        Meter(writer, 110, 24, height=120, width=30, style=Meter.BAR, ptcolor=GREEN, value=humidity / 100)
    else:
        year, month, day, _, hour, minute, second, _ = when
        Label(writer, 48, 16, f"{year:04d}-{month:02d}-{day:02d}")
        Label(writer, 72, 16, f"{hour:02d}:{minute:02d}:{second:02d}", fgcolor=GREEN)
    Label(writer, 264, 16, "A: PREVIOUS  B: NEXT  C: SENSORS")
    for index, color in enumerate((BLACK, WHITE, YELLOW, RED, BLUE, GREEN)):
        canvas.rect(index * (canvas.width // 6), 300, canvas.width // 6, 60, color, True)


def poll_page(buttons, page):
    buttons.update()
    for button in (buttons.a, buttons.b, buttons.c):
        while True:
            event = button.pop_event()
            if event is None:
                break
            if event == PRESS:
                page = 0 if button.name == "C" else (page + (1 if button.name == "B" else -1)) % 2
    return page


async def main(rotation=1):
    canvas = buttons = waiting = None
    try:
        canvas = SSD(rotation)
        buttons = Buttons()
        bus = papercolor.i2c()
        sensor, rtc = SHT4X(bus), RX8130(bus)
        page = 0
        rendered = None
        while True:
            if waiting is not None and waiting.done():
                await waiting
                waiting = None
            page = poll_page(buttons, page)
            if page != rendered:
                temperature, humidity = sensor.measure()
                draw_page(canvas, page, temperature, humidity, rtc.datetime())
                refresh(canvas)
                rendered = page
                if waiting is None:
                    waiting = asyncio.create_task(canvas.wait())
            await asyncio.sleep_ms(10)
    finally:
        if buttons is not None:
            buttons.close()
        if canvas is not None:
            if waiting is not None:
                await waiting
            await canvas.wait()
            canvas.close()


if __name__ == "__main__":
    asyncio.run(main())
