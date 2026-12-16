# SPDX-License-Identifier: MIT

import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_display.py"
CANVAS_PATH = MODULE_PATH.with_name("papercolor_framebuf.py")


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
        self.frames = []
        self.uploaded = None

    def is_open(self):
        return self.open

    def init(self):
        if self.init_error is not None:
            raise self.init_error
        self.open = True

    def busy(self):
        return self.active

    def upload(self, buffer, rotation):
        if self.error is not None:
            raise self.error
        self.uploaded = buffer, rotation

    def refresh_start(self):
        self.frames.append(self.uploaded)
        self.active = True

    def close(self):
        if self.active:
            raise OSError(16, "BUSY")
        if self.error is not None:
            raise self.error
        self.open = False
        self.closes += 1


class DisplayTestCase(unittest.TestCase):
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


class DisplayTests(DisplayTestCase):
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


class FakeFrameBuffer:
    def __init__(self, buffer, width, height, format, stride):
        self.buffer = buffer

    def fill(self, color):
        self.buffer[:] = bytes((color * 17,)) * len(self.buffer)


class CanvasTests(DisplayTestCase):
    def setUp(self):
        super().setUp()
        framebuf = types.SimpleNamespace(FrameBuffer=FakeFrameBuffer, GS4_HMSB=2)
        micropython = types.SimpleNamespace(const=lambda value: value)
        with patch.dict(
            sys.modules,
            {"framebuf": framebuf, "micropython": micropython, "papercolor_display": self.module},
        ):
            spec = importlib.util.spec_from_file_location("canvas_test", CANVAS_PATH)
            self.canvas_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.canvas_module)
        self.canvas_module.time = self.module.time
        self.canvas = self.canvas_module.Canvas(display=self.display)

    def test_commits_freeze_active_and_coalesce_only_latest_pending(self):
        self.canvas.show()
        self.canvas.buffer[0] = 0x22
        self.canvas.show()
        self.canvas.buffer[0] = 0x33
        self.canvas.show()
        self.assertEqual(len(self.native.frames), 1)
        self.assertEqual(self.native.frames[0][0][0], 0x11)

        async def sleep_ms(delay):
            self.now += delay
            self.native.active = False

        with patch.object(asyncio, "sleep_ms", sleep_ms, create=True):
            asyncio.run(self.canvas.wait())
        self.assertEqual([frame[0][0] for frame in self.native.frames], [0x11, 0x33])
        self.assertFalse(self.canvas.show())
        self.assertEqual(len(self.native.frames), 2)

    def test_reverting_to_active_image_cancels_pending_commit(self):
        self.canvas.show()
        self.canvas.buffer[0] = 0x33
        self.canvas.show()
        self.canvas.buffer[0] = 0x11
        self.canvas.show()
        self.native.active = False
        asyncio.run(self.canvas.wait())
        self.assertEqual(len(self.native.frames), 1)

    def test_cancelled_wait_retains_work_and_does_not_cut_active_power(self):
        self.canvas.show()
        self.canvas.buffer[0] = 0x33
        self.canvas.show()

        async def sleep_ms(delay):
            self.now += delay
            await asyncio.sleep(0)

        async def cancel_wait():
            task = asyncio.create_task(self.canvas.wait())
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with patch.object(asyncio, "sleep_ms", sleep_ms, create=True):
            asyncio.run(cancel_wait())
        with self.assertRaises(OSError):
            self.canvas.close()
        self.assertTrue(self.power.enabled)
        self.native.active = False
        self.canvas.close()
        self.assertFalse(self.power.enabled)
        self.assertEqual(len(self.native.frames), 1)

    def test_pending_deadline_prevents_another_physical_refresh(self):
        self.canvas.show()
        self.canvas.buffer[0] = 0x33
        self.canvas.show()
        self.native.active = False
        with self.assertRaises(OSError) as caught:
            asyncio.run(self.canvas.wait(0))
        self.assertEqual(caught.exception.args[0], 116)
        self.assertEqual(len(self.native.frames), 1)
        self.assertTrue(self.power.enabled)

    def test_failed_upload_does_not_claim_a_successful_commit(self):
        self.native.error = ValueError("invalid palette")
        with self.assertRaisesRegex(ValueError, "invalid palette"):
            self.canvas.show()
        self.assertEqual(self.native.frames, [])
        self.native.error = None
        self.assertTrue(self.canvas.show())


if __name__ == "__main__":
    unittest.main()
