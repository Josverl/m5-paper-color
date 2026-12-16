# SPDX-License-Identifier: MIT
"""Hardware-only native spike: overwrites the panel with six horizontal bands."""

import asyncio
import gc
import json
import time

import ed2208_native
import esp32
import papercolor


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
        "psram": esp32.idf_heap_info(1 << 10),
    }


async def exercise():
    power = papercolor.power()
    previous_power = power.is_display_power_enabled()
    power.set_display_power(True)
    await asyncio.sleep_ms(20)
    gc.collect()
    print("before", json.dumps(memory()))
    for cycle in range(3):
        started = time.ticks_ms()
        init_ms, upload_ms, native_bytes, pixel_bytes = ed2208_native.proof_start()
        assert pixel_bytes == 120000
        assert ed2208_native.proof_busy()
        try:
            ed2208_native.proof_start()
        except OSError as error:
            assert error.args[0] == 16  # MP_EBUSY is not exported by this port's errno module.
        else:
            raise AssertionError("active refresh allowed a reset")
        previous = time.ticks_ms()
        poll_gap = 0
        while ed2208_native.proof_busy():
            if time.ticks_diff(time.ticks_ms(), started) > 45000:
                # Deliberately do not remove power or reset a timed-out panel.
                raise OSError(116, "ED2208 BUSY timeout; display rail left enabled")
            await asyncio.sleep_ms(10)
            now = time.ticks_ms()
            poll_gap = max(poll_gap, time.ticks_diff(now, previous))
            previous = now
        assert power.is_display_power_enabled()
        print(
            "cycle",
            cycle + 1,
            json.dumps(
                {
                    "init_ms": init_ms,
                    "blocking_draw_upload_ms": upload_ms,
                    "native_retained_bytes": native_bytes,
                    "pixel_bytes": pixel_bytes,
                    "total_ms": time.ticks_diff(time.ticks_ms(), started),
                    "busy_poll_max_gap_ms": poll_gap,
                    "after": memory(),
                }
            ),
        )
    power.set_display_power(previous_power)
    print("ED2208 electrical checks passed; HUMAN visual confirmation still required")
    print("Expected top to bottom: black, white, yellow, red, blue, green")


asyncio.run(exercise())
