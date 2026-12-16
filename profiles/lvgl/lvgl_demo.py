# SPDX-License-Identifier: MIT

"""Deliberately committed LVGL dashboard; no animations or automatic waveform."""

import asyncio

import lvgl as lv
import papercolor
from papercolor_lvgl import LVDisplay
from rx8130 import RX8130
from sht4x import SHT4X


def build_page(bridge, temperature, humidity, when):
    screen = bridge.display.get_screen_active()
    screen.set_style_bg_color(lv.color_hex(0xFFFFFF), 0)
    title = lv.label(screen)
    title.set_text("PAPERCOLOR LVGL 9.3")
    title.set_pos(16, 16)
    title.set_style_text_color(lv.color_hex(0x0000FF), 0)
    status = lv.label(screen)
    status.set_pos(16, 48)
    year, month, day, _, hour, minute, second, _ = when
    status.set_text(f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}\n{temperature:.1f} C  {humidity:.1f} %")
    bar = lv.bar(screen)
    bar.set_pos(16, 110)
    bar.set_size(300, 24)
    bar.set_range(0, 100)
    bar.set_style_anim_duration(0, 0)
    bar.set_style_bg_color(lv.color_hex(0x00FF00), lv.PART.INDICATOR)
    bar.set_value(int(humidity), False)
    selected = lv.label(screen)
    selected.set_pos(16, 220)
    selected.set_text("A/B: PREVIOUS/NEXT  C: ENTER")

    def clicked(event):
        selected.set_text("SELECTED: " + event.get_target_obj().get_child(0).get_text())

    for index, name in enumerate(("SENSORS", "CLOCK")):
        button = lv.button(screen)
        button.set_pos(16 + index * 180, 160)
        button.set_size(160, 40)
        button.set_style_anim_duration(0, 0)
        text = lv.label(button)
        text.set_text(name)
        button.add_event_cb(clicked, lv.EVENT.CLICKED, None)
        bridge.group.add_obj(button)
    for index, color in enumerate((0x000000, 0xFFFFFF, 0xFFFF00, 0xFF0000, 0x0000FF, 0x00FF00)):
        swatch = lv.obj(screen)
        swatch.set_pos(index * (bridge.canvas.width // 6), 300)
        swatch.set_size(bridge.canvas.width // 6, 60)
        swatch.set_style_bg_color(lv.color_hex(color), 0)
        swatch.set_style_border_width(0, 0)
        swatch.set_style_radius(0, 0)
    return selected


async def main(rotation=1):
    bridge = waiting = None
    try:
        bridge = LVDisplay(rotation)
        bus = papercolor.i2c()
        temperature, humidity = SHT4X(bus).measure()
        build_page(bridge, temperature, humidity, RX8130(bus).datetime())
        bridge.commit()
        waiting = asyncio.create_task(bridge.wait())
        while True:
            if waiting is not None and waiting.done():
                await waiting
                waiting = None
            if bridge.tick():
                bridge.commit()
                if waiting is None:
                    waiting = asyncio.create_task(bridge.wait())
            await asyncio.sleep_ms(5)
    finally:
        if bridge is not None:
            try:
                if waiting is not None:
                    await waiting
            finally:
                if bridge.canvas is not None:
                    await bridge.canvas.wait()
                bridge.close()


if __name__ == "__main__":
    asyncio.run(main())
