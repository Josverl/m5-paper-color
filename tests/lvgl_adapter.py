# SPDX-License-Identifier: MIT
# MicroPython VFS is synchronous; exercise real SD I/O during panel BUSY.
# ruff: noqa: ASYNC230

"""Device qualification for native RGB565 tiles and the optional LVGL profile."""

import _thread
import asyncio
import gc
import hashlib
import json
import os
import time
import unittest

import esp32
import lvgl as lv
import papercolor
from lvgl_demo import build_page
from papercolor_buttons import PRESS
from papercolor_display import Display
from papercolor_framebuf import Canvas
from papercolor_lvgl import LVDisplay
from papercolor_sd import PaperColorSD
from rx8130 import RX8130
from sht4x import SHT4X

import ed2208_native as native

PATH = "/sd/.papercolor-lvgl-805e0bc.bin"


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


class TrackedBridge(LVDisplay):
    def __init__(self, rotation, display):
        self.flushes = 0
        self.threads = set()
        super().__init__(rotation, display)

    def _flush(self, display, area, pixels):
        self.threads.add(_thread.get_ident())
        self.flushes += 1
        super()._flush(display, area, pixels)

    def _read_input(self, indev, data):
        self.threads.add(_thread.get_ident())
        super()._read_input(indev, data)


async def drain(bridge):
    waiting = asyncio.create_task(bridge.wait())
    try:
        while not waiting.done():
            bridge.tick()
            await asyncio.sleep_ms(5)
        await waiting
    finally:
        if not waiting.done():
            await waiting


async def exercise():
    gc.collect()
    print("before", json.dumps(memory()))
    bridge = None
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

    task = asyncio.create_task(monitor())
    await asyncio.sleep_ms(0)
    bus = papercolor.i2c()
    temperature, humidity = SHT4X(bus).measure()
    when = RX8130(bus).datetime()
    try:
        for rotation in (0, 1):
            display = TrackedDisplay()
            bridge = TrackedBridge(rotation, display)
            selected = build_page(bridge, temperature, humidity, when)
            started = time.ticks_ms()
            assert bridge.commit()
            assert bridge.flushes > 1 and bridge._complete
            first = display.images[0]
            assert bridge.canvas.busy()
            try:
                await bridge.wait(0)
            except OSError as error:
                assert error.args[0] == 116
            else:
                raise AssertionError("active wait must report timeout")
            try:
                bridge.close()
            except OSError as error:
                assert error.args[0] == 16
            else:
                raise AssertionError("active close unexpectedly succeeded")
            assert bridge.display is not None and bridge.input is not None
            selected.set_text("SUPERSEDED")
            assert not bridge.commit()
            bridge.buttons.b._queue(PRESS)
            bridge.input.read()
            bridge.buttons.c._queue(PRESS)
            bridge.input.read()
            assert "CLOCK" in selected.get_text(), "keypad next/enter did not select CLOCK"
            assert not bridge.commit()
            latest = hashlib.sha256(bridge.canvas.buffer).digest()
            assert display.images == [first]
            assert hashlib.sha256(bridge.canvas._shown).digest() == first

            if rotation == 0:
                storage = PaperColorSD(papercolor.power(), papercolor.spi())
                created = False
                try:
                    storage.open()
                    storage.mount()
                    assert PATH.rsplit("/", 1)[1] not in os.listdir("/sd"), "refusing to overwrite an existing file"
                    payload = bytes(range(256)) * 16
                    assert bridge.canvas.busy()
                    with open(PATH, "wb") as file:
                        created = True
                        assert file.write(payload) == len(payload)
                    os.sync()
                    with open(PATH, "rb") as file:
                        assert file.read() == payload
                    assert bridge.canvas.busy()
                    print("busy_sd_roundtrip_bytes", len(payload))
                finally:
                    if created:
                        os.remove(PATH)
                        os.sync()
                    storage.close()

            await drain(bridge)
            assert display.images == [first, latest]
            assert bridge.threads == {_thread.get_ident()}
            print(
                "rotation",
                rotation,
                "flushes",
                bridge.flushes,
                "two_refreshes_ms",
                time.ticks_diff(time.ticks_ms(), started),
                json.dumps(memory()),
            )
            if rotation == 1:
                started = time.ticks_ms()
                while time.ticks_diff(time.ticks_ms(), started) < 60000:
                    bridge.tick()
                    assert not bridge.commit()
                    await asyncio.sleep_ms(100)
                assert len(display.images) == 2
                print("unchanged_ms", time.ticks_diff(time.ticks_ms(), started), "extra_refreshes", 0)
            bridge.close()
            bridge = None
            gc.collect()
    finally:
        try:
            if bridge is not None:
                await bridge.canvas.wait()
                bridge.close()
        finally:
            done = True
            await task
    assert not native.is_open() and not native.sd_ready()
    print("closed", "max_heartbeat_gap_ms", max_gap, json.dumps(memory()))


class LVGLAdapterTests(unittest.TestCase):
    def test_native_copy_completion_and_error_ack(self):
        class Receiver(LVDisplay):
            def __init__(self):
                self.canvas = Canvas(display=object())
                self._copy = native.blit_rgb565
                self._error = None

        class Flush:
            ready = 0
            last = False

            def flush_ready(self):
                self.ready += 1

            def flush_is_last(self):
                return self.last

        class Pixels:
            source = b"\x00\xf8"

            def __dereference__(self, size):
                return self.source

        receiver, display, pixels = Receiver(), Flush(), Pixels()
        receiver.display = display
        area = lv.area_t()
        area.x1 = area.x2 = 1
        area.y1 = area.y2 = 0
        receiver._flush(display, area, pixels)
        assert display.ready == 1 and not receiver._complete
        assert receiver.canvas.buffer[0] == 0x13
        display.last = True
        pixels.source = b"\x1f\x00"
        receiver._flush(display, area, pixels)
        pixels.source = b""
        assert display.ready == 2 and receiver._complete
        assert receiver.canvas.buffer[0] == 0x15
        receiver._flush(display, area, pixels)
        assert display.ready == 3 and not receiver._complete
        with self.assertRaises(ValueError):
            receiver.commit()
        assert not native.is_open()
        print("multi-tile boundary, source reuse and exactly-once success/error acknowledgements passed")

    def test_panel_composition_and_keypad(self):
        asyncio.run(exercise())

    def test_shutdown_of_application_during_refresh(self):
        from lvgl_demo import main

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
            print("LVGL application cancellation drained BUSY and closed safely")

        asyncio.run(cancel_application())

    def test_allocation_failure_and_recovery(self):
        pressure = []
        for size in (65536, 4096):
            try:
                while True:
                    pressure.append(bytearray(size))
            except MemoryError:
                pass
        failed = False
        bridge = None
        try:
            bridge = LVDisplay()
        except MemoryError:
            failed = True
        finally:
            pressure.clear()
            gc.collect()
            if bridge is not None:
                bridge.close()
        self.assertTrue(failed)
        self.assertFalse(native.is_open())
        bridge = LVDisplay()
        bridge.close()
        print("frontend allocation failure left baseline ownership usable")


if __name__ == "__main__":
    unittest.main()
