# SPDX-License-Identifier: MIT

"""GUI-free SHT40/RX8130 dashboard; run explicitly, never at import."""

import asyncio

import papercolor
from papercolor_framebuf import BLACK, BLUE, GREEN, RED, WHITE, YELLOW, Canvas
from rx8130 import RX8130
from sht4x import SHT4X


def draw_status(canvas, temperature, humidity, when, status="READY"):
    """Compose one page using only native framebuf primitives."""
    canvas.fill(WHITE)
    canvas.rect(16, 16, canvas.width - 32, 32, BLUE, True)
    canvas.text("PAPERCOLOR", 24, 28, WHITE)
    canvas.text(f"{when[0]:04d}-{when[1]:02d}-{when[2]:02d}", 16, 72, BLACK)
    canvas.text(f"{when[4]:02d}:{when[5]:02d}", 16, 96, BLACK)
    canvas.text(f"TEMPERATURE  {temperature:.1f} C", 16, 144, RED)
    canvas.text(f"HUMIDITY     {humidity:.1f} %", 16, 176, GREEN)
    canvas.rect(16, 200, canvas.width - 32, 24, BLACK)
    canvas.rect(18, 202, int((canvas.width - 36) * humidity / 100), 20, GREEN, True)
    canvas.text(status, 16, 256, BLACK)
    swatch = (canvas.width - 32) // 6
    for index, color in enumerate((BLACK, WHITE, YELLOW, RED, BLUE, GREEN)):
        canvas.rect(16 + index * swatch, canvas.height - 64, swatch, 40, color, True)
    canvas.rect(16, canvas.height - 64, swatch * 6, 40, BLACK)


async def main():
    bus = papercolor.i2c()
    sensor = SHT4X(bus)
    clock = RX8130(bus)
    canvas = Canvas()
    try:
        while True:
            temperature, humidity = sensor.measure()
            draw_status(canvas, temperature, humidity, clock.datetime())
            canvas.show()
            await canvas.wait()
            await asyncio.sleep(60)
    finally:
        if not canvas.busy():
            canvas.close()


if __name__ == "__main__":
    asyncio.run(main())
