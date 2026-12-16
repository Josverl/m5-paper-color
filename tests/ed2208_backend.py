# SPDX-License-Identifier: MIT
"""Device test: replaces the image with six bands and red/blue orientation markers."""

import asyncio
import gc
import json
import time
import unittest

import esp32
import papercolor
from papercolor_display import Display

import ed2208_native as native


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
        "psram": esp32.idf_heap_info(1 << 10),
    }


def expect_error(operation, error_type, number=None):
    try:
        operation()
    except error_type as error:
        if number is not None:
            assert error.args[0] == number
    else:
        raise AssertionError("operation unexpectedly succeeded")


def pattern(rotation):
    palette = (0, 1, 2, 3, 5, 6)
    if rotation == 2:
        palette = (6, 5, 3, 2, 1, 0)
    width, height = (600, 400) if rotation & 1 else (400, 600)
    frame = bytearray(120000)
    for y in range(height):
        for x in range(0, width, 2):
            pair = 0
            for dx in (0, 1):
                color = palette[(x + dx) // 100 if rotation & 1 else y // 100]
                if 17 <= y < 62:
                    if 31 <= x + dx < 62:
                        color = 3
                    elif 62 <= x + dx < 93:
                        color = 5
                pair = (pair << 4) | color
            frame[(y * width + x) // 2] = pair
    return frame


async def heartbeat(display):
    previous = time.ticks_ms()
    max_gap = count = 0
    while display.busy():
        now = time.ticks_ms()
        max_gap = max(max_gap, time.ticks_diff(now, previous))
        previous = now
        count += 1
        await asyncio.sleep_ms(5)
    return count, max_gap


async def exercise(display, power):
    expect_error(lambda: Display(power), OSError, 16)
    expect_error(display.refresh_start, ValueError)
    for rotation in range(4):
        frame = pattern(rotation)
        expect_error(lambda frame=frame: display.upload(memoryview(frame)[:-1]), ValueError)
        expect_error(lambda frame=frame: display.upload(frame, 4), ValueError)
        saved = frame[0]
        for invalid in (0x04, 0x40, 0x17, 0x71):
            frame[0] = invalid
            expect_error(lambda frame=frame: display.upload(frame), ValueError)
        frame[0] = saved
        started = time.ticks_ms()
        display.upload(frame, rotation)
        upload_ms = time.ticks_diff(time.ticks_ms(), started)
        frame[:] = b"\x11" * len(frame)
        del frame
        gc.collect()
        started = time.ticks_ms()
        display.refresh_start()
        refresh_start_ms = time.ticks_diff(time.ticks_ms(), started)
        assert display.busy()
        for operation in (display.close, display.sleep, display.wake, display.refresh_start, lambda: display.upload(b"")):
            expect_error(operation, OSError, 16)
        try:
            await display.wait(0)
        except OSError as error:
            assert error.args[0] == 116
        else:
            raise AssertionError("zero-deadline wait did not time out during BUSY")
        assert power.is_display_power_enabled()
        _, (heartbeats, max_gap) = await asyncio.gather(display.wait(), heartbeat(display))
        assert heartbeats > 1
        completed_ms = time.ticks_diff(time.ticks_ms(), started)
        expect_error(display.refresh_start, ValueError)
        started = time.ticks_ms()
        display.sleep()
        sleep_ms = time.ticks_diff(time.ticks_ms(), started)
        started = time.ticks_ms()
        display.wake()
        wake_ms = time.ticks_diff(time.ticks_ms(), started)
        print(
            "cycle",
            rotation,
            json.dumps(
                {
                    "upload_ms": upload_ms,
                    "refresh_start_ms": refresh_start_ms,
                    "completion_ms": completed_ms,
                    "sleep_ms": sleep_ms,
                    "wake_ms": wake_ms,
                    "heartbeats": heartbeats,
                    "max_heartbeat_gap_ms": max_gap,
                    "memory": memory(),
                }
            ),
        )
    started = time.ticks_ms()
    display.close()
    display.close()
    assert not native.is_open()
    print("close_ms", time.ticks_diff(time.ticks_ms(), started), "released", json.dumps(memory()))
    expect_error(display.busy, RuntimeError)
    assert "lvgl" not in __import__("sys").modules
    print("Native backend checks passed; confirm bands and moving orientation markers visually")


class BackendTests(unittest.TestCase):
    def test_cycles(self):
        power = papercolor.power()
        gc.collect()
        print("before", json.dumps(memory()))
        started = time.ticks_ms()
        display = Display(power)
        print("init_ms", time.ticks_diff(time.ticks_ms(), started), "allocated", json.dumps(memory()))
        try:
            asyncio.run(exercise(display, power))
        finally:
            if native.is_open() and not native.busy():
                display.close()

    def test_native_allocation_failure(self):
        power = papercolor.power()
        original_power = power.set_display_power(True)
        pressure = []
        try:
            while True:
                pressure.append(bytearray(65536))
        except MemoryError:
            pass
        allocation_failed = False
        try:
            native.init()
        except MemoryError:
            allocation_failed = True
        finally:
            pressure.clear()
            gc.collect()
        if native.is_open():
            native.close()
        power.set_display_power(original_power)
        self.assertTrue(allocation_failed)
        self.assertFalse(native.is_open())
        # A failed allocation must not poison subsequent initialization.
        display = Display(power)
        display.close()
        print("Native allocation failure surfaced, released ownership and allowed reinitialization")


if __name__ == "__main__":
    unittest.main()
