# SPDX-License-Identifier: MIT

import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_sleep.py"


class FakePin:
    IN = 0
    PULL_UP = 2
    level = 1

    def __init__(self, number, mode, pull):
        self.number = number

    def value(self):
        return self.level


class SleepTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        FakePin.level = 1
        self.machine = types.SimpleNamespace(Pin=FakePin, deepsleep=self.sleep)
        esp32 = types.SimpleNamespace(
            wake_on_ext0=lambda pin, level: self.events.append(("ext0", {"pin": pin, "level": level})),
            wake_on_ext1=lambda pins, level: self.events.append(("ext1", {"pins": pins, "level": level})),
        )
        modules = {
            "os": types.SimpleNamespace(sync=lambda: self.events.append("sync")),
            "machine": self.machine,
            "esp32": esp32,
            "papercolor": types.SimpleNamespace(RTC_IRQ=7, BUTTON_A=10, BUTTON_B=9, BUTTON_C=1),
        }
        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location("sleep_test", MODULE_PATH)
            self.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.module)
        self.display = types.SimpleNamespace(wait=self.wait, close=lambda: self.events.append("display close"))
        self.audio = types.SimpleNamespace(close=lambda: self.events.append("audio close"))

    async def wait(self):
        self.events.append("physical wait")

    def sleep(self, milliseconds):
        self.events.append(("sleep", milliseconds))
        raise OSError("native sleep rejected")

    def test_cleanup_order_and_native_failure_leave_awake_with_explicit_cause(self):
        with self.assertRaisesRegex(OSError, "native sleep rejected"):
            asyncio.run(self.module.deepsleep(2000, self.display, (self.audio,), wake_pin=9))
        self.assertEqual(self.events[:4], ["sync", "audio close", "physical wait", "display close"])
        self.assertEqual(self.events[4], ("ext1", {"pins": (), "level": 0}))
        self.assertEqual(self.events[5][1]["pin"].number, 9)
        self.assertEqual(self.events[-2:], [("sleep", 2000), ("ext0", {"pin": None, "level": False})])

    def test_failed_close_does_not_cut_display_or_enter_sleep(self):
        def fail():
            raise OSError("unmount failed")

        with self.assertRaisesRegex(OSError, "unmount failed"):
            asyncio.run(self.module.deepsleep(2000, self.display, (types.SimpleNamespace(close=fail),)))
        self.assertEqual(self.events, ["sync"])

    def test_panel_timeout_does_not_close_or_sleep(self):
        async def timeout():
            raise OSError("BUSY timeout")

        self.display.wait = timeout
        with self.assertRaisesRegex(OSError, "BUSY timeout"):
            asyncio.run(self.module.deepsleep(2000, self.display))
        self.assertEqual(self.events, ["sync"])

    def test_held_wake_input_and_missing_failsafe_are_rejected_before_cleanup(self):
        FakePin.level = 0
        with self.assertRaisesRegex(RuntimeError, "already active"):
            asyncio.run(self.module.deepsleep(2000, wake_pin=7))
        with self.assertRaisesRegex(ValueError, "positive"):
            asyncio.run(self.module.deepsleep(0))
        self.assertEqual(self.events, [])

    def test_interrupt_during_panel_wait_preserves_ownership_and_aborts_sleep(self):
        async def interrupted():
            raise KeyboardInterrupt

        self.display.wait = interrupted
        with self.assertRaises(KeyboardInterrupt):
            asyncio.run(self.module.deepsleep(2000, self.display))
        self.assertEqual(self.events, ["sync"])


if __name__ == "__main__":
    unittest.main()
