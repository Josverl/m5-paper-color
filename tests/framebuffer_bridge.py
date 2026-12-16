# SPDX-License-Identifier: MIT

"""Device qualification: updates the display and reads the SHT40/RX8130."""

import asyncio
import gc
import hashlib
import json
import sys
import time
import unittest

import esp32
import framebuf
import papercolor
from dashboard import draw_status
from papercolor_display import Display
from papercolor_framebuf import BLUE, GREEN, RED, WHITE, YELLOW, Canvas
from rx8130 import RX8130
from sht4x import SHT4X


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "psram": esp32.idf_heap_info(1 << 10),
        "dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
    }


class TrackedDisplay(Display):
    def __init__(self):
        self.images = []
        super().__init__()

    def upload(self, buffer, rotation=0):
        super().upload(buffer, rotation)
        self.images.append(hashlib.sha256(buffer).digest())


async def exercise():
    gc.collect()
    print("before", json.dumps(memory()))
    monitor_done = False
    max_gap = 0

    async def monitor():
        nonlocal max_gap
        previous = report = time.ticks_ms()
        while not monitor_done:
            now = time.ticks_ms()
            max_gap = max(max_gap, time.ticks_diff(now, previous))
            previous = now
            if time.ticks_diff(now, report) >= 10000:
                print("heartbeat", "max_gap_ms", max_gap)
                report = now
            await asyncio.sleep_ms(5)

    task = asyncio.create_task(monitor())
    await asyncio.sleep_ms(0)
    bus = papercolor.i2c()
    temperature, humidity = SHT4X(bus).measure()
    when = RX8130(bus).datetime()
    display = TrackedDisplay()
    canvas = Canvas(rotation=1, display=display)
    try:
        # Verify the bridge's packing at clipped/odd edges using actual native primitives.
        canvas.fill(WHITE)
        canvas.rect(-1, -1, 4, 3, RED, True)
        assert canvas.buffer[0] == 0x33
        assert canvas.pixel(2, 1) == RED
        assert canvas.pixel(3, 1) == WHITE
        canvas.rect(1, 3, 3, 1, GREEN, True)
        assert canvas.pixel(0, 3) == WHITE
        assert canvas.pixel(3, 3) == GREEN
        assert canvas.pixel(4, 3) == WHITE
        glyph = framebuf.FrameBuffer(bytearray(1), 3, 1, framebuf.MONO_HLSB)
        glyph.pixel(0, 0, 1)
        glyph.pixel(2, 0, 1)
        palette = framebuf.FrameBuffer(bytearray(1), 2, 1, framebuf.GS4_HMSB)
        palette.pixel(0, 0, WHITE)
        palette.pixel(1, 0, YELLOW)
        canvas.blit(glyph, canvas.width - 2, 5, -1, palette)
        assert canvas.pixel(canvas.width - 2, 5) == YELLOW
        assert canvas.pixel(canvas.width - 1, 5) == WHITE

        draw_status(canvas, temperature, humidity, when, "FIRST")
        canvas.pixel(0, 0, RED)
        canvas.pixel(1, 0, BLUE)
        assert canvas.buffer[0] == 0x35
        first = hashlib.sha256(canvas.buffer).digest()
        assert canvas.show()
        print("active", json.dumps(memory()))
        draw_status(canvas, temperature, humidity, when, "SUPERSEDED")
        assert not canvas.show()
        draw_status(canvas, temperature, humidity, when, "LATEST")
        latest = hashlib.sha256(canvas.buffer).digest()
        assert not canvas.commit()
        assert display.images == [first]
        assert canvas._shown[0] == 0x35
        print("active_and_pending", json.dumps(memory()))
        await canvas.wait()
        assert display.images == [first, latest]

        started = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), started) < 60000:
            assert not canvas.show()
            await asyncio.sleep_ms(100)
        unchanged_ms = time.ticks_diff(time.ticks_ms(), started)
        assert unchanged_ms >= 60000
        assert len(display.images) == 2
        print("unchanged_ms", unchanged_ms, "physical_refreshes", len(display.images))

        saved = canvas.buffer[0]
        canvas.pixel(0, 0, 4)
        try:
            canvas.show()
        except ValueError:
            pass
        else:
            raise AssertionError("invalid palette accepted")
        canvas.buffer[0] = saved
        assert not canvas.show()
        assert len(display.images) == 2

        draw_status(canvas, temperature, humidity, when, "CANCELLATION SAFE")
        assert canvas.show()
        waiting = asyncio.create_task(canvas.wait())
        await asyncio.sleep_ms(20)
        waiting.cancel()
        try:
            await waiting
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("cancelled wait unexpectedly succeeded")
        assert canvas.busy()
        assert papercolor.power().is_display_power_enabled()
        try:
            canvas.close()
        except OSError as error:
            assert error.args[0] == 16
        else:
            raise AssertionError("active close unexpectedly succeeded")
        await canvas.wait()
        assert len(display.images) == 3
        assert all(name not in sys.modules for name in ("lvgl", "gui", "u8g2"))
        print("completed", "max_heartbeat_gap_ms", max_gap, json.dumps(memory()))
    finally:
        monitor_done = True
        await task
        if not canvas.busy():
            canvas.close()
    gc.collect()
    print("closed", json.dumps(memory()))


class FramebufferBridgeTests(unittest.TestCase):
    def test_dashboard_commits_and_safe_lifecycle(self):
        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
