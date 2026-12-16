# SPDX-License-Identifier: MIT
# MicroPython's synchronous VFS is part of the measured workload.

"""Device measurements, not a latency gate: three dashboard refresh cycles."""

import asyncio
import gc
import json
import os
import time
import unittest

import esp32
import papercolor
from dashboard import draw_status
from papercolor_buttons import PRESS, Buttons
from papercolor_display import Display
from papercolor_framebuf import Canvas
from papercolor_sd import PaperColorSD
from rx8130 import RX8130
from sht4x import SHT4X

import ed2208_native as native

PATH = "/sd/.papercolor-latency-e077014.bin"


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "psram": esp32.idf_heap_info(1 << 10),
        "dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
    }


class TimedDisplay(Display):
    def __init__(self):
        self.upload_us = self.start_us = 0
        super().__init__()

    def upload(self, buffer, rotation=0):
        started = time.ticks_us()
        super().upload(buffer, rotation)
        self.upload_us = time.ticks_diff(time.ticks_us(), started)

    def refresh_start(self):
        started = time.ticks_us()
        super().refresh_start()
        self.started_at = time.ticks_us()
        self.start_us = time.ticks_diff(self.started_at, started)


async def exercise():
    assert not native.is_open()
    power = papercolor.power()
    original_power = power.is_display_power_enabled()
    bus = papercolor.i2c()
    sensor, clock = SHT4X(bus), RX8130(bus)
    buttons = Buttons()
    storage = PaperColorSD(power, papercolor.spi())
    assert storage.card_present(), "approved SD card is absent"
    payload = bytes(range(256)) * 16
    tile = b"\x00\x00\xff\xff\xe0\xff\x00\xf8\x1f\x00\xe0\x07" * 4000
    samples, gaps, input_us, heaps = [], {}, [], []
    phase = "idle"
    pending = None
    running = True
    created = False
    display = canvas = None

    async def monitor():
        nonlocal pending
        previous = time.ticks_us()
        reported = time.ticks_ms()
        while running:
            now = time.ticks_us()
            gaps[phase] = max(gaps.get(phase, 0), time.ticks_diff(now, previous))
            previous = now
            buttons.update()
            while True:
                event = buttons.b.pop_event()
                if event is None:
                    break
                if event == PRESS and pending is not None:
                    name, queued_at = pending
                    input_us.append((name, time.ticks_diff(time.ticks_us(), queued_at)))
                    pending = None
            if phase == "waveform_wait" and time.ticks_diff(time.ticks_ms(), reported) >= 5000:
                print("waveform heartbeat", gaps[phase])
                reported = time.ticks_ms()
            await asyncio.sleep_ms(5)

    def queue_input(name):
        nonlocal phase, pending
        phase = name
        assert pending is None
        pending = (name, time.ticks_us())
        buttons.b._queue(PRESS)

    async def measure(name, operation, *args):
        nonlocal phase
        await asyncio.sleep_ms(10)
        queue_input(name)
        started = time.ticks_us()
        result = operation(*args)
        elapsed = time.ticks_diff(time.ticks_us(), started)
        samples.append((name, elapsed))
        await asyncio.sleep_ms(10)
        assert pending is None, "queued application input was not consumed"
        phase = "idle"
        return result

    def roundtrip():
        nonlocal created
        assert display is not None
        assert display.busy()
        with open(PATH, "wb") as file:
            created = True
            assert file.write(payload) == len(payload)
        os.sync()
        with open(PATH, "rb") as file:
            assert file.read() == payload
        assert display.busy(), "SD work must finish during physical BUSY"

    task = asyncio.create_task(monitor())
    try:
        for cycle in range(3):
            gc.collect()
            heaps.append(("before", cycle, memory()))
            display = await measure("display_init", TimedDisplay)
            canvas = await measure("canvas_init", Canvas, 1, display)
            await measure("rgb565_48000", native.blit_rgb565, canvas.buffer, 600, 0, 0, 600, 40, tile)
            assert canvas.buffer[:3] == b"\x01\x23\x56"
            temperature, humidity = await measure("sensor_sample", sensor.measure)
            when = await measure("rtc_sample", clock.datetime)
            await measure("draw_dashboard", draw_status, canvas, temperature, humidity, when, "LATENCY MEASURED")
            snapshot = await measure("snapshot_120000", bytes, canvas.buffer)
            assert snapshot == canvas.buffer
            del snapshot
            if cycle == 0:
                await measure("upload_only", display.upload, canvas.buffer, 1)
                await measure("refresh_start_only", display.refresh_start)
                await measure("sd_open", storage.open)
                await measure("sd_mount", storage.mount)
                before_directory = set(os.listdir("/sd"))
                try:
                    os.stat(PATH)
                except OSError as error:
                    assert error.args[0] == 2
                else:
                    raise RuntimeError("test path exists; refusing to overwrite")
            else:
                assert await measure("canvas_commit", canvas.show)
            samples.append(("native_upload", display.upload_us))
            samples.append(("native_refresh_start", display.start_us))
            heaps.append(("active", cycle, memory()))
            await measure("sd_roundtrip_4096", roundtrip)
            await asyncio.sleep_ms(10)
            queue_input("waveform_wait")
            started = time.ticks_us()
            await display.wait()
            samples.append(("remaining_busy_wait", time.ticks_diff(time.ticks_us(), started)))
            samples.append(("physical_busy", time.ticks_diff(time.ticks_us(), display.started_at)))
            await asyncio.sleep_ms(10)
            assert pending is None
            phase = "idle"
            if cycle:
                assert not await measure("unchanged_commit", canvas.show)
            await measure("sleep", display.sleep)
            await measure("wake_reset", display.wake)
            await measure("close", canvas.close)
            canvas = display = None
            gc.collect()
            heaps.append(("closed", cycle, memory()))
        os.remove(PATH)
        created = False
        os.sync()
        assert set(os.listdir("/sd")) == before_directory
    finally:
        try:
            if display is not None:
                await display.wait()
                display.close()
        finally:
            try:
                if created:
                    os.remove(PATH)
                    os.sync()
                storage.close()
            finally:
                running = False
                await task
                buttons.close()
    assert not native.is_open() and not native.sd_ready()
    assert power.is_display_power_enabled() == original_power
    print(json.dumps({"samples_name_us": samples, "heartbeat_gap_us": gaps, "queued_input_us": input_us, "heaps": heaps}))


class DisplayLatencyTests(unittest.TestCase):
    def test_phase_latency_and_application_progress(self):
        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
