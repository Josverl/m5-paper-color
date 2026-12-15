# SPDX-FileCopyrightText: 2026 M5Stack Technology CO LTD
# SPDX-License-Identifier: MIT

"""Nonblocking events for the three PaperColor user buttons."""

from micropython import const


PRESS = const(1)
HOLD = const(2)
RELEASE = const(3)

DEFAULT_DEBOUNCE_MS = const(10)
DEFAULT_HOLD_MS = const(500)
_EVENT_CAPACITY = const(8)


class Button:
    """Debounced active-low button with a bounded edge-event queue."""

    def __init__(
        self,
        pin,
        debounce_ms=DEFAULT_DEBOUNCE_MS,
        hold_ms=DEFAULT_HOLD_MS,
        name="",
    ):
        from time import ticks_diff, ticks_ms
        from machine import Pin

        self.name = name
        self.pin = pin
        self.debounce_ms = debounce_ms
        self.hold_ms = hold_ms
        self.is_pressed = False
        self.was_pressed = False
        self.was_held = False
        self.was_released = False
        self._ticks_ms = ticks_ms
        self._ticks_diff = ticks_diff
        self._raw_pressed = pin.value() == 0
        self._stable_pressed = self._raw_pressed
        self._raw_changed_at = ticks_ms()
        self._hold_sent = False
        self._events = [None] * _EVENT_CAPACITY
        self._event_head = 0
        self._event_tail = 0
        self._event_count = 0
        self._event_overflow = False
        self._closed = False
        pin.irq(
            trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING,
            handler=self._irq,
        )

    def update(self, now=None):
        if self._closed:
            raise RuntimeError("PaperColor button is closed")
        if now is None:
            now = self._ticks_ms()
        self.was_pressed = False
        self.was_held = False
        self.was_released = False

        raw_pressed = self.pin.value() == 0
        if raw_pressed != self._raw_pressed:
            self._edge(raw_pressed, now)
        else:
            self._settle(now)

        self.is_pressed = self._stable_pressed
        return self

    def pop_event(self):
        if self._event_overflow:
            self._event_overflow = False
            raise RuntimeError("PaperColor %s button event queue overflow" % self.name)
        if self._event_count == 0:
            return None
        event = self._events[self._event_head]
        self._events[self._event_head] = None
        self._event_head = (self._event_head + 1) % _EVENT_CAPACITY
        self._event_count -= 1
        return event

    def close(self):
        if self._closed:
            return
        self.pin.irq(handler=None)
        self._closed = True

    def _irq(self, pin):
        now = self._ticks_ms()
        self._edge(pin.value() == 0, now)

    def _edge(self, raw_pressed, now):
        self._settle(now)
        self._raw_pressed = raw_pressed
        self._raw_changed_at = now

    def _settle(self, now):
        elapsed = self._ticks_diff(now, self._raw_changed_at)
        if elapsed < self.debounce_ms:
            return

        if self._raw_pressed != self._stable_pressed:
            self._stable_pressed = self._raw_pressed
            self.is_pressed = self._stable_pressed
            if self._stable_pressed:
                self._hold_sent = False
                self.was_pressed = True
                self._queue(PRESS)
            else:
                self.was_released = True
                self._queue(RELEASE)

        if (
            self._stable_pressed
            and not self._hold_sent
            and elapsed >= self.hold_ms
        ):
            self._hold_sent = True
            self.was_held = True
            self._queue(HOLD)

    def _queue(self, event):
        if self._event_count == _EVENT_CAPACITY:
            self._event_overflow = True
            return
        self._events[self._event_tail] = event
        self._event_tail = (self._event_tail + 1) % _EVENT_CAPACITY
        self._event_count += 1


class Buttons:
    """Own button pins and expose A/B/C as independently debounced inputs."""

    def __init__(
        self,
        pins=None,
        debounce_ms=DEFAULT_DEBOUNCE_MS,
        hold_ms=DEFAULT_HOLD_MS,
    ):
        if pins is None:
            from machine import Pin
            from papercolor import BUTTON_A, BUTTON_B, BUTTON_C

            pins = (
                Pin(BUTTON_A, Pin.IN, Pin.PULL_UP),
                Pin(BUTTON_B, Pin.IN, Pin.PULL_UP),
                Pin(BUTTON_C, Pin.IN, Pin.PULL_UP),
            )
        if len(pins) != 3:
            raise ValueError("PaperColor requires three user-button pins")

        self.a = Button(pins[0], debounce_ms, hold_ms, "A")
        self.b = Button(pins[1], debounce_ms, hold_ms, "B")
        self.c = Button(pins[2], debounce_ms, hold_ms, "C")
        self._buttons = (self.a, self.b, self.c)

    def update(self, now=None):
        if now is None:
            from time import ticks_ms

            now = ticks_ms()
        for button in self._buttons:
            button.update(now)
        return self

    def close(self):
        for button in self._buttons:
            button.close()
