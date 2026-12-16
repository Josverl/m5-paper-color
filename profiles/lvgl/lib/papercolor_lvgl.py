# SPDX-License-Identifier: MIT

"""Explicit LVGL9.3 composition into the shared packed Canvas, on the VM thread."""

import time

import lvgl as lv
from papercolor_buttons import PRESS, Buttons
from papercolor_framebuf import Canvas

import ed2208_native as native


class LVDisplay:
    def __init__(self, rotation=0, display=None, buttons=None):
        self._copy = native.blit_rgb565
        self.canvas = self.display = self.input = self.group = None
        self.buttons = buttons
        self._owns_buttons = buttons is None
        self._error = None
        self._complete = False
        self._key_down = False
        self._key = lv.KEY.ENTER
        self._input_changed = False
        self._last_tick = time.ticks_ms()
        self.buffer = bytearray(48000)
        try:
            if not lv.is_initialized():
                lv.init()
            self.canvas = Canvas(rotation, display)
            self.display = lv.display_create(self.canvas.width, self.canvas.height)
            if self.display is None:
                raise MemoryError("LVGL display allocation failed")
            self.display.set_color_format(lv.COLOR_FORMAT.RGB565)
            self.display.set_buffers(self.buffer, None, len(self.buffer), lv.DISPLAY_RENDER_MODE.PARTIAL)
            self.display.set_flush_cb(self._flush)
            self.group = lv.group_create()
            self.input = lv.indev_create()
            if self.group is None or self.input is None:
                raise MemoryError("LVGL input allocation failed")
            if self.buttons is None:
                self.buttons = Buttons()
            self._keys = ((self.buttons.a, lv.KEY.PREV), (self.buttons.b, lv.KEY.NEXT), (self.buttons.c, lv.KEY.ENTER))
            self.input.set_type(lv.INDEV_TYPE.KEYPAD)
            self.input.set_display(self.display)
            self.input.set_group(self.group)
            self.input.set_read_cb(self._read_input)
        except Exception:
            self.close()
            raise

    def _flush(self, display, area, pixels):
        self._complete = False
        try:
            if self._error is None:
                assert self.canvas is not None
                width, height = area.x2 - area.x1 + 1, area.y2 - area.y1 + 1
                self._copy(self.canvas.buffer, self.canvas.width, area.x1, area.y1, width, height, pixels.__dereference__(width * height * 2))
                self._complete = bool(display.flush_is_last())
        except Exception as error:
            self._error = error
        finally:
            # Release LVGL's tile exactly once, including failed copies.
            display.flush_ready()

    def _read_input(self, indev, data):
        data.key = self._key
        data.state = lv.INDEV_STATE.RELEASED
        data.continue_reading = False
        if self._error is not None:
            return
        try:
            if self._key_down:
                self._key_down = False
                data.continue_reading = True
                return
            assert self.buttons is not None
            self.buttons.update()
            for button, key in self._keys:
                while True:
                    event = button.pop_event()
                    if event is None:
                        break
                    if event == PRESS:
                        self._key = data.key = key
                        self._key_down = True
                        self._input_changed = True
                        data.state = lv.INDEV_STATE.PRESSED
                        data.continue_reading = True
                        return
        except Exception as error:
            self._error = error

    def _check(self):
        if self._error is not None:
            raise self._error
        if self.display is None or self.canvas is None:
            raise RuntimeError("LVGL display is closed")
        return self.canvas

    def tick(self):
        """Process VM-thread timers/input, not physical refreshes."""
        self._check()
        self._input_changed = False
        now = time.ticks_ms()
        lv.tick_inc(time.ticks_diff(now, self._last_tick))
        self._last_tick = now
        lv.timer_handler()
        self._check()
        return self._input_changed

    def commit(self):
        """Compose all dirty tiles, then explicitly submit one complete page."""
        canvas = self._check()
        lv.refr_now(self.display)
        self._check()
        if not self._complete:
            raise RuntimeError("LVGL did not complete its frame")
        return canvas.show()

    async def wait(self, timeout_ms=45000):
        canvas = self._check()
        await canvas.wait(timeout_ms)

    def close(self):
        """Refuse an active panel before deleting GUI or owned button state."""
        if self.canvas is not None:
            self.canvas.close()
            self.canvas = None
        if self.input is not None:
            self.input.delete()
            self.input = None
        if self.group is not None:
            self.group.delete()
            self.group = None
        if self.display is not None:
            self.display.delete()
            self.display = None
        if self._owns_buttons and self.buttons is not None:
            self.buttons.close()
            self.buttons = None
