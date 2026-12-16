# SPDX-License-Identifier: MIT

import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_display.py"


class FakePower:
    def __init__(self):
        self.enabled = False
        self.writes = []

    def set_display_power(self, enabled):
        previous = self.enabled
        self.enabled = enabled
        self.writes.append(enabled)
        return previous


class FakeNative(types.ModuleType):
    def __init__(self):
        super().__init__("ed2208_native")
        self.open = False
        self.active = False
        self.error = None
        self.init_error = None
        self.closes = 0

    def is_open(self):
        return self.open

    def init(self):
        if self.init_error is not None:
            raise self.init_error
        self.open = True

    def busy(self):
        return self.active

    def close(self):
        if self.active:
            raise OSError(16, "BUSY")
        if self.error is not None:
            raise self.error
        self.open = False
        self.closes += 1


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.native = FakeNative()
        with patch.dict(sys.modules, {"ed2208_native": self.native}):
            spec = importlib.util.spec_from_file_location("display_test", MODULE_PATH)
            self.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.module)
        self.power = FakePower()
        self.display = self.module.Display(self.power)
        self.now = 0
        self.module.time = types.SimpleNamespace(ticks_ms=lambda: self.now, ticks_diff=lambda a, b: a - b)

    def test_exclusive_owner_and_idempotent_close_restore_rail(self):
        with self.assertRaises(OSError):
            self.module.Display(self.power)
        self.assertEqual(self.power.writes, [True])
        self.display.close()
        self.display.close()
        self.assertEqual(self.native.closes, 1)
        self.assertEqual(self.power.writes, [True, False])
        with self.assertRaises(RuntimeError):
            self.display.busy()

    def test_active_close_refuses_to_cut_panel_power(self):
        self.native.active = True
        with self.assertRaises(OSError):
            self.display.close()
        self.assertTrue(self.power.enabled)
        self.assertTrue(self.native.open)
        self.assertEqual(self.power.writes, [True])

    def test_native_shutdown_failure_preserves_rail_and_error(self):
        self.native.error = OSError("transfer failed")
        with self.assertRaisesRegex(OSError, "transfer failed"):
            self.display.close()
        self.assertTrue(self.power.enabled)
        self.assertEqual(self.native.closes, 0)

    def test_allocation_failure_restores_rail(self):
        self.display.close()
        self.native.init_error = MemoryError("framebuffer")
        with self.assertRaises(MemoryError):
            self.module.Display(self.power)
        self.assertFalse(self.power.enabled)
        self.assertFalse(self.native.open)

    def test_initialization_transport_failure_leaves_rail_enabled(self):
        self.display.close()
        self.native.init_error = OSError("transfer failed")
        with self.assertRaisesRegex(OSError, "transfer failed"):
            self.module.Display(self.power)
        self.assertTrue(self.power.enabled)

    def test_failed_rail_restore_cannot_close_a_subsequent_owner(self):
        with patch.object(self.power, "set_display_power", side_effect=OSError("rail write failed")), self.assertRaises(OSError):
            self.display.close()
        replacement = self.module.Display(self.power)
        self.display.close()
        self.assertTrue(self.native.open)
        replacement.close()

    def test_wait_timeout_keeps_owner_and_rail_until_real_completion(self):
        self.native.active = True

        async def sleep_ms(delay):
            self.now += delay

        with patch.object(asyncio, "sleep_ms", sleep_ms, create=True), self.assertRaises(OSError) as caught:
            asyncio.run(self.display.wait(20))
        self.assertEqual(caught.exception.args[0], 116)
        self.assertTrue(self.power.enabled)
        self.assertTrue(self.native.open)
        self.native.active = False
        self.display.close()
        self.assertFalse(self.power.enabled)

    def test_wait_yields_and_preserves_a_preexisting_rail(self):
        self.display.close()
        self.power.enabled = True
        display = self.module.Display(self.power)
        self.native.active = True

        async def sleep_ms(delay):
            self.now += delay
            if self.now == 20:
                self.native.active = False

        with patch.object(asyncio, "sleep_ms", sleep_ms, create=True):
            asyncio.run(display.wait())
        self.assertEqual(self.now, 20)
        display.close()
        self.assertTrue(self.power.enabled)


if __name__ == "__main__":
    unittest.main()
