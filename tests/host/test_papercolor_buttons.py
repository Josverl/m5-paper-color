import importlib.util
import sys
import types
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_buttons.py"


class Clock:
    now = 0

    @classmethod
    def ticks_ms(cls):
        return cls.now

    @staticmethod
    def ticks_diff(end, start):
        return end - start


class FakePin:
    def __init__(self, value=1):
        self._value = value
        self.handler = None
        self.trigger = None
        self.irq_calls = []

    def value(self):
        return self._value

    def irq(self, trigger=None, handler=None):
        if trigger is not None:
            self.trigger = trigger
        self.handler = handler
        self.irq_calls.append((trigger, handler))
        return self

    def change(self, value):
        changed = self._value != value
        self._value = value
        if changed and self.handler is not None:
            self.handler(self)


class ButtonTests(unittest.TestCase):
    def load_module(self):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        time = types.ModuleType("time")
        time.ticks_ms = Clock.ticks_ms
        time.ticks_diff = Clock.ticks_diff
        machine = types.ModuleType("machine")
        machine.Pin = type(
            "Pin",
            (),
            {"IRQ_FALLING": 1, "IRQ_RISING": 2},
        )
        sys.modules["micropython"] = micropython
        sys.modules["time"] = time
        sys.modules["machine"] = machine
        spec = importlib.util.spec_from_file_location("papercolor_buttons_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        Clock.now = 0
        self.module = self.load_module()
        self.pin = FakePin()

    def tearDown(self):
        sys.modules.pop("micropython", None)
        sys.modules.pop("time", None)
        sys.modules.pop("machine", None)

    def events(self, button):
        result = []
        while True:
            event = button.pop_event()
            if event is None:
                return result
            result.append(event)

    def test_short_press_is_captured_between_polls(self):
        button = self.module.Button(self.pin)
        Clock.now = 100
        self.pin.change(0)
        Clock.now = 111
        self.pin.change(1)
        Clock.now = 121

        button.update()

        self.assertEqual(self.events(button), [self.module.PRESS, self.module.RELEASE])
        self.assertFalse(button.is_pressed)

    def test_bounce_does_not_emit_events(self):
        button = self.module.Button(self.pin)
        Clock.now = 100
        self.pin.change(0)
        Clock.now = 104
        self.pin.change(1)
        Clock.now = 120

        button.update()

        self.assertEqual(self.events(button), [])

    def test_hold_is_emitted_once(self):
        button = self.module.Button(self.pin, hold_ms=500)
        Clock.now = 100
        self.pin.change(0)
        Clock.now = 600
        button.update()
        Clock.now = 700
        button.update()
        Clock.now = 710
        self.pin.change(1)
        Clock.now = 720
        button.update()

        self.assertEqual(
            self.events(button),
            [self.module.PRESS, self.module.HOLD, self.module.RELEASE],
        )
        self.assertFalse(button.is_pressed)

    def test_update_resets_edge_flags_without_replaying_events(self):
        button = self.module.Button(self.pin)
        Clock.now = 10
        self.pin.change(0)
        Clock.now = 20
        button.update()

        self.assertTrue(button.was_pressed)
        button.update()
        self.assertFalse(button.was_pressed)
        self.assertFalse(button.was_released)
        self.assertEqual(self.events(button), [self.module.PRESS])

    def test_buttons_share_one_update_time_and_close_irq_handlers(self):
        pins = (FakePin(), FakePin(), FakePin())
        buttons = self.module.Buttons(pins)

        Clock.now = 25
        pins[0].change(0)
        Clock.now = 35
        buttons.update()
        buttons.close()

        self.assertEqual(self.events(buttons.a), [self.module.PRESS])
        self.assertEqual(self.events(buttons.b), [])
        self.assertEqual(self.events(buttons.c), [])
        self.assertTrue(all(pin.handler is None for pin in pins))

    def test_event_overflow_is_reported_to_consumer(self):
        button = self.module.Button(self.pin, debounce_ms=1, hold_ms=10_000)
        now = 0
        for _ in range(9):
            now += 2
            Clock.now = now
            self.pin.change(0)
            now += 2
            Clock.now = now
            self.pin.change(1)
            now += 2
            Clock.now = now
            button.update()

        with self.assertRaisesRegex(RuntimeError, "event queue overflow"):
            button.pop_event()

    def test_close_is_idempotent(self):
        button = self.module.Button(self.pin)

        button.close()
        button.close()

        self.assertTrue(button._closed)
        self.assertEqual(len(self.pin.irq_calls), 2)

    def test_buttons_require_three_pins(self):
        with self.assertRaisesRegex(ValueError, "three user-button pins"):
            self.module.Buttons((FakePin(), FakePin()))


if __name__ == "__main__":
    unittest.main()
