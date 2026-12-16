# SPDX-License-Identifier: MIT
"""Run with mpremote on the LVGL profile; renders in RAM, not on the panel."""

import _thread
import asyncio
import gc
import json
import sys
import time

import esp32


def memory():
    return {
        "gc_alloc": gc.mem_alloc(),
        "gc_free": gc.mem_free(),
        "internal_dma": esp32.idf_heap_info((1 << 11) | (1 << 3) | esp32.HEAP_DATA),
        "psram": esp32.idf_heap_info(1 << 10),
    }


gc.collect()
before_import = memory()
import ed2208_native
import lvgl as lv

print("native_contract", ed2208_native.contract())
assert sys.implementation._build == "M5STACK_PAPERCOLOR-lvgl"
assert lv.version_major() == 9 and lv.version_minor() == 3
assert lv.is_initialized()

# Exercise the generated 64-bit conversion, including its truncating behavior.
# Keep this check within the binding's signed 64-bit C contract. The generator's
# truncating conversion for arbitrary big integers is not a supported input.
for value in (0, -1, 1 << 40, -(1 << 40), (1 << 63) - 1, -(1 << 63)):
    assert lv.pow(value, 1) == value

stats = {
    "flushes": 0,
    "frames": 0,
    "clicks": 0,
    "rendered_bytes": 0,
    "gc_peak": gc.mem_alloc(),
    "heartbeat_max_ms": 0,
}
vm_thread = _thread.get_ident()
display = lv.display_create(400, 600)
display.set_color_format(lv.COLOR_FORMAT.RGB565)
draw_buffer = bytearray(400 * 60 * 2)
display.set_buffers(draw_buffer, None, len(draw_buffer), lv.DISPLAY_RENDER_MODE.PARTIAL)


def flush(disp, area, pixels):
    assert _thread.get_ident() == vm_thread
    size = (area.x2 - area.x1 + 1) * (area.y2 - area.y1 + 1) * 2
    assert 0 < size <= 48000
    assert 0 <= area.x1 <= area.x2 < 400
    assert 0 <= area.y1 <= area.y2 < 600
    view = pixels.__dereference__(size)
    stats["pixel_sample"] = view[0] ^ view[-1]
    stats["rendered_bytes"] += size
    stats["flushes"] += 1
    stats["frames"] += bool(disp.flush_is_last())
    stats["gc_peak"] = max(stats["gc_peak"], gc.mem_alloc())
    gc.collect()
    disp.flush_ready()


def clicked(event):
    assert _thread.get_ident() == vm_thread
    assert event.get_code() == lv.EVENT.CLICKED
    stats["clicks"] += 1


display.set_flush_cb(flush)
screen = lv.screen_active()
label = lv.label(screen)
label.set_text("PaperColor LVGL 9.3")
button = lv.button(screen)
button.set_pos(20, 60)
button.set_size(180, 50)
button.add_event_cb(clicked, lv.EVENT.CLICKED, None)
button_label = lv.label(button)
button_label.set_text("Native + LVGL")
bar = lv.bar(screen)
bar.set_pos(20, 140)
bar.set_size(300, 30)
bar.set_range(0, 100)

# Only LVGL's rooted object graph now retains the callbacks and pixel storage.
del flush, clicked, draw_buffer, label, button_label
gc.collect()
widgets = memory()
running = True


async def heartbeat():
    last = time.ticks_ms()
    while running:
        await asyncio.sleep_ms(10)
        now = time.ticks_ms()
        stats["heartbeat_max_ms"] = max(stats["heartbeat_max_ms"], time.ticks_diff(now, last))
        last = now


async def exercise():
    global running
    task = asyncio.create_task(heartbeat())
    try:
        for value in range(50):
            bar.set_value(value * 2, False)
            if value % 10 == 0:
                button.send_event(lv.EVENT.CLICKED, None)
            lv.tick_inc(20)
            lv.timer_handler()
            stats["gc_peak"] = max(stats["gc_peak"], gc.mem_alloc())
            gc.collect()
            await asyncio.sleep_ms(20)
    finally:
        running = False
        await task


try:
    asyncio.run(exercise())
    assert stats["rendered_bytes"] >= 400 * 600 * 2 and stats["frames"] > 0
    assert stats["clicks"] == 5
    assert stats["heartbeat_max_ms"] <= 100
    print(
        json.dumps(
            {
                "before_import": before_import,
                "widgets": widgets,
                "after_render": memory(),
                "stats": stats,
            }
        )
    )
finally:
    display.delete()
    lv.deinit()
    gc.collect()

print("LVGL build checks passed")
