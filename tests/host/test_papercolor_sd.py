# SPDX-License-Identifier: MIT

import importlib.util
import sys
import types
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_sd.py"


class FakePower:
    def __init__(self, present=True, sd_power=False):
        self.present = present
        self.sd_power = sd_power
        self.detect_state = ("saved-detect",)
        self.prepare_calls = 0
        self.restore_calls = []

    def prepare_sd_detect(self):
        self.prepare_calls += 1
        return self.detect_state

    def restore_sd_detect(self, state):
        self.restore_calls.append(state)

    def is_sd_present(self):
        return self.present

    def is_sd_power_enabled(self):
        return self.sd_power

    def set_sd_power(self, enabled):
        previous = self.sd_power
        self.sd_power = enabled
        return previous


class FakeSPI:
    def __init__(self):
        self.deinit_calls = 0

    def deinit(self):
        self.deinit_calls += 1


class FakeCS:
    OUT = 3

    def __init__(self):
        self.value = 1
        self.inits = 0

    def init(self, mode, value=1):
        self.inits += 1
        self.value = value

    def __call__(self, value):
        self.value = value


class FakeCard:
    def __init__(self, spi, cs, baudrate):
        self.spi = spi
        self.cs = cs
        self.baudrate = baudrate
        self.sectors = 1024


class FakeOS(types.ModuleType):
    def __init__(self):
        super().__init__("os")
        self.mounts = []
        self.unmounts = []
        self.umount_error = None

    def mount(self, card, path):
        self.mounts.append((card, path))

    def umount(self, path):
        if self.umount_error is not None:
            raise self.umount_error
        self.unmounts.append(path)


class PaperColorSDTests(unittest.TestCase):
    def load_module(self):
        spec = importlib.util.spec_from_file_location("papercolor_sd_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.module = self.load_module()
        self.power = FakePower()
        self.spi = FakeSPI()
        self.cs = FakeCS()
        self.sd = self.module.PaperColorSD(
            self.power,
            self.spi,
            cs_factory=lambda: self.cs,
            card_factory=FakeCard,
        )

    def test_card_probe_restores_detection_state(self):
        self.assertTrue(self.sd.card_present())
        self.assertEqual(self.power.restore_calls, [self.power.detect_state])

    def test_open_mount_close_restores_power_and_transport(self):
        fake_os = FakeOS()
        real_os = sys.modules["os"]
        sys.modules["os"] = fake_os
        try:
            self.sd.open(400000)
            path = self.sd.mount("/test-sd")
            self.sd.close()
        finally:
            sys.modules["os"] = real_os

        self.assertEqual(path, "/test-sd")
        self.assertFalse(self.power.sd_power)
        self.assertEqual(self.spi.deinit_calls, 1)
        self.assertEqual(self.cs.value, 1)
        self.assertEqual(self.power.restore_calls, [self.power.detect_state])

    def test_no_card_reports_absence_and_restores_everything(self):
        self.power.present = False

        with self.assertRaisesRegex(OSError, "no SD card"):
            self.sd.open()

        self.assertFalse(self.power.sd_power)
        self.assertEqual(self.spi.deinit_calls, 1)
        self.assertEqual(self.power.restore_calls, [self.power.detect_state])

    def test_card_failure_cleans_up_supply_and_detect_configuration(self):
        def fail(spi, cs, baudrate):
            raise OSError("card unreadable")

        self.sd = self.module.PaperColorSD(
            self.power,
            self.spi,
            cs_factory=lambda: self.cs,
            card_factory=fail,
        )

        with self.assertRaisesRegex(OSError, "card unreadable"):
            self.sd.open()

        self.assertFalse(self.power.sd_power)
        self.assertEqual(self.spi.deinit_calls, 1)
        self.assertEqual(self.power.restore_calls, [self.power.detect_state])

    def test_unmount_failure_preserves_mounted_card_power_and_allows_retry(self):
        fake_os = FakeOS()
        fake_os.umount_error = OSError("unmount failed")
        real_os = sys.modules["os"]
        sys.modules["os"] = fake_os
        try:
            self.sd.open()
            self.sd.mount()
            with self.assertRaisesRegex(OSError, "unmount failed"):
                self.sd.close()
            self.assertTrue(self.power.sd_power)
            self.assertEqual(self.spi.deinit_calls, 0)
            self.assertEqual(self.power.restore_calls, [])
            self.assertIsNotNone(self.sd.card)
            fake_os.umount_error = None
            self.sd.close()
        finally:
            sys.modules["os"] = real_os

        self.assertFalse(self.power.sd_power)
        self.assertEqual(self.spi.deinit_calls, 1)
        self.assertEqual(self.power.restore_calls, [self.power.detect_state])

    def test_original_sd_power_is_preserved(self):
        self.power.sd_power = True

        self.sd.open()
        self.sd.close()

        self.assertTrue(self.power.sd_power)

    def test_closed_sd_rejects_mount(self):
        with self.assertRaisesRegex(RuntimeError, "not open"):
            self.sd.mount()


if __name__ == "__main__":
    unittest.main()
