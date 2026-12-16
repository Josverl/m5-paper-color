# SPDX-License-Identifier: MIT

import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, mock_open, patch


class SampleTests(unittest.TestCase):
    def setUp(self):
        self.button = Mock()
        self.button.pop_event.side_effect = [1]
        self.canvas = Mock()
        self.canvas.busy.return_value = True
        self.storage = Mock()
        self.cleanup = AsyncMock()
        self.os = types.SimpleNamespace(sync=Mock())
        modules = {
            "papercolor": types.SimpleNamespace(BUTTON_B=9, power=Mock(), spi=Mock(), i2c=Mock()),
            "machine": types.SimpleNamespace(Pin=Mock(IN=0, PULL_UP=2)),
            "dashboard": types.SimpleNamespace(draw_status=Mock()),
            "papercolor_buttons": types.SimpleNamespace(PRESS=1, Button=Mock(return_value=self.button)),
            "papercolor_framebuf": types.SimpleNamespace(Canvas=Mock(return_value=self.canvas)),
            "papercolor_sd": types.SimpleNamespace(PaperColorSD=Mock(return_value=self.storage)),
            "papercolor_sleep": types.SimpleNamespace(prepare=self.cleanup),
            "rx8130": types.SimpleNamespace(RX8130=Mock()),
            "sht4x": types.SimpleNamespace(SHT4X=Mock()),
        }
        modules["rx8130"].RX8130.return_value.datetime.return_value = (2026, 12, 16, 2, 23, 30, 0, 0)
        modules["sht4x"].SHT4X.return_value.measure.return_value = (23.25, 46.5)
        path = Path(__file__).parents[2] / "romfs" / "record_sample.py"
        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location("sample_test", path)
            self.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.module)
        self.module.os = self.os
        self.module.time = types.SimpleNamespace(ticks_ms=lambda: 0, ticks_diff=lambda now, start: now - start)
        self.files = mock_open()
        self.files.return_value.write.side_effect = len

    def test_explicit_press_appends_current_sample_then_cleans_up(self):
        with patch("builtins.open", self.files):
            record, busy = asyncio.run(self.module.main("/sd/readings.csv"))
        self.assertEqual(record, "2026-12-16T23:30:00,23.25,46.50\n")
        self.assertTrue(busy)
        self.files.assert_called_once_with("/sd/readings.csv", "a")
        self.os.sync.assert_called_once()
        self.cleanup.assert_awaited_once_with(self.canvas, (self.button, self.storage))

    def test_failed_write_propagates_and_still_drains_resources(self):
        self.files.return_value.write.side_effect = OSError("card full")
        with patch("builtins.open", self.files), self.assertRaisesRegex(OSError, "card full"):
            asyncio.run(self.module.main("/sd/readings.csv"))
        self.os.sync.assert_not_called()
        self.cleanup.assert_awaited_once_with(self.canvas, (self.button, self.storage))

    def test_no_press_times_out_without_creating_log(self):
        self.module.time.ticks_ms = Mock(side_effect=[0, 45001])
        with patch("builtins.open", self.files), self.assertRaisesRegex(OSError, "no B press"):
            asyncio.run(self.module.main("/sd/readings.csv"))
        self.files.assert_not_called()
        self.cleanup.assert_awaited_once_with(self.canvas, (self.button, self.storage))

    def test_cancellation_before_press_does_not_create_log_and_still_cleans_up(self):
        self.button.pop_event.side_effect = [None]
        with (
            patch("builtins.open", self.files),
            patch.object(asyncio, "sleep_ms", AsyncMock(side_effect=asyncio.CancelledError), create=True),
            self.assertRaises(asyncio.CancelledError),
        ):
            asyncio.run(self.module.main("/sd/readings.csv"))
        self.files.assert_not_called()
        self.cleanup.assert_awaited_once_with(self.canvas, (self.button, self.storage))


if __name__ == "__main__":
    unittest.main()
