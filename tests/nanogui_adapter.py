# SPDX-License-Identifier: MIT

"""Device qualification for the optional nano-gui ROMFS profile."""

import asyncio
import gc
import hashlib
import json
import time
import unittest

import esp32
import framebuf
import papercolor
from papercolor_buttons import PRESS, Buttons
from papercolor_display import Display
from rx8130 import RX8130
from sht4x import SHT4X

import ed2208_native as native


class TrackedDisplay(Display):
    def __init__(self):
        self.images = []
        super().__init__()

    def upload(self, buffer, rotation=0):
        super().upload(buffer, rotation)
        self.images.append(hashlib.sha256(buffer).digest())


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "psram": esp32.idf_heap_info(1 << 10),
        "dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
    }


async def exercise():
    gc.collect()
    print("before", json.dumps(memory()))
    started = time.ticks_ms()
    import nanogui_font
    from color_setup import SSD
    from gui.core.nanogui import DObject, refresh
    from gui.core.writer import CWriter, Writer
    from nanogui_demo import draw_page, poll_page
    from papercolor_framebuf import BLACK, WHITE

    print("imports_ms", time.ticks_diff(time.ticks_ms(), started), json.dumps(memory()))
    assert not native.is_open(), "profile imports must not acquire the panel"
    buttons = Buttons()
    canvas = None
    done = False
    max_gap = 0

    async def monitor():
        nonlocal max_gap
        previous = report = time.ticks_ms()
        while not done:
            now = time.ticks_ms()
            max_gap = max(max_gap, time.ticks_diff(now, previous))
            previous = now
            if time.ticks_diff(now, report) >= 10000:
                print("heartbeat", "max_gap_ms", max_gap)
                report = now
            await asyncio.sleep_ms(5)

    monitor_task = asyncio.create_task(monitor())
    await asyncio.sleep_ms(0)
    bus = papercolor.i2c()
    temperature, humidity = SHT4X(bus).measure()
    when = RX8130(bus).datetime()
    try:
        for rotation in (0, 1):
            display = TrackedDisplay()
            canvas = SSD(rotation=rotation, display=display)
            assert isinstance(canvas, framebuf.FrameBuffer)
            # Compare actual CWriter palette blitting against native text pixels.
            writer = CWriter(canvas, nanogui_font, BLACK, WHITE, verbose=False)
            Writer.set_textpos(canvas, 0, 0)
            writer.printstring("ABC")
            reference = framebuf.FrameBuffer(bytearray(24 * 8 // 2), 24, 8, framebuf.GS4_HMSB)
            reference.fill(WHITE)
            reference.text("ABC", 0, 0, BLACK)
            for y in range(8):
                for x in range(24):
                    assert canvas.pixel(x, y) == reference.pixel(x, y)

            started = time.ticks_ms()
            draw_page(canvas, 0, temperature, humidity, when)
            first = hashlib.sha256(canvas.buffer).digest()
            refresh(canvas)
            assert display.images == [first], "no initial blank refresh is allowed"
            assert canvas.busy()
            assert canvas._shown == bytes(canvas.buffer)
            # Feed real application button queues, without pretending to press hardware.
            buttons.b._queue(PRESS)
            page = poll_page(buttons, 0)
            assert page == 1
            draw_page(canvas, page, temperature, humidity, when)
            refresh(canvas)
            buttons.c._queue(PRESS)
            page = poll_page(buttons, page)
            assert page == 0
            draw_page(canvas, page, temperature + 1, humidity, when)
            latest = hashlib.sha256(canvas.buffer).digest()
            refresh(canvas)
            assert display.images == [first]
            assert hashlib.sha256(canvas._shown).digest() == first
            try:
                await canvas.wait(0)
            except OSError as error:
                assert error.args[0] == 116
            else:
                raise AssertionError("active wait must report deadline expiry")
            waiting = asyncio.create_task(canvas.wait())
            await asyncio.sleep_ms(20)
            waiting.cancel()
            try:
                await waiting
            except asyncio.CancelledError:
                pass
            else:
                raise AssertionError("cancelled wait unexpectedly succeeded")
            try:
                canvas.close()
            except OSError as error:
                assert error.args[0] == 16
            else:
                raise AssertionError("active GUI close unexpectedly succeeded")
            assert canvas in DObject.devices
            assert papercolor.power().is_display_power_enabled()
            await canvas.wait()
            assert display.images == [first, latest]
            print("rotation", rotation, "two_refreshes_ms", time.ticks_diff(time.ticks_ms(), started), json.dumps(memory()))

            if rotation == 1:
                started = time.ticks_ms()
                while time.ticks_diff(time.ticks_ms(), started) < 60000:
                    refresh(canvas)
                    await asyncio.sleep_ms(100)
                assert len(display.images) == 2
                print("unchanged_ms", time.ticks_diff(time.ticks_ms(), started), "extra_refreshes", 0)
                assert not DObject.devices[canvas]
            canvas.close()
            assert canvas not in DObject.devices
            assert id(canvas) not in Writer.state
            canvas = None
            gc.collect()
    finally:
        buttons.close()
        try:
            if canvas is not None:
                await canvas.wait()
                canvas.close()
        finally:
            done = True
            await monitor_task
    print("closed", "max_heartbeat_gap_ms", max_gap, json.dumps(memory()))
    assert not native.is_open()


class NanoGUITests(unittest.TestCase):
    def test_packed_widgets_and_explicit_commits(self):
        asyncio.run(exercise())

    def test_shutdown_of_application_during_refresh(self):
        from nanogui_demo import main

        async def cancel_application():
            application = asyncio.create_task(main())
            try:
                await asyncio.sleep_ms(1000)
                assert native.is_open() and native.busy()
            finally:
                application.cancel()
                try:
                    await application
                except asyncio.CancelledError:
                    pass
                else:
                    raise AssertionError("cancelled application unexpectedly returned")
            assert not native.is_open()
            print("application cancellation drained physical BUSY and closed safely")

        asyncio.run(cancel_application())


if __name__ == "__main__":
    unittest.main()
