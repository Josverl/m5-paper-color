import importlib.util
import sys
import types
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_rgb.py"


class FakePower:
    def __init__(self, enabled=False):
        self.enabled = enabled
        self.states = []
        self.restore_error = None

    def is_rgb_power_enabled(self):
        return self.enabled

    def set_rgb_power(self, enabled):
        previous = self.enabled
        self.enabled = enabled
        self.states.append(enabled)
        if self.restore_error is not None and not enabled:
            raise self.restore_error
        return previous


class FakePixels:
    def __init__(self, write_error=None):
        self.colors = [(0, 0, 0), (0, 0, 0)]
        self.writes = 0
        self.write_error = write_error

    def fill(self, color):
        self.colors = [color, color]

    def __setitem__(self, index, value):
        self.colors[index] = value

    def write(self):
        self.writes += 1
        if self.write_error is not None:
            raise self.write_error


class RGBTests(unittest.TestCase):
    def load_module(self):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        sys.modules["micropython"] = micropython
        spec = importlib.util.spec_from_file_location("papercolor_rgb_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.module = self.load_module()

    def tearDown(self):
        sys.modules.pop("micropython", None)

    def test_construction_does_not_power_or_create_pixels(self):
        power = FakePower()
        created = []
        self.module.RGBLEDs(power, pixel_factory=lambda: created.append(True))

        self.assertEqual(power.states, [])
        self.assertEqual(created, [])

    def test_open_write_and_close_restore_original_off_state(self):
        power = FakePower(False)
        pixels = FakePixels()
        rgb = self.module.RGBLEDs(power, pixel_factory=lambda: pixels)

        rgb.open()
        rgb.set(((8, 0, 0), (0, 8, 0)))
        rgb.close()

        self.assertEqual(power.states[0], True)
        self.assertEqual(power.states[-1], False)
        self.assertEqual(pixels.colors, [(0, 0, 0), (0, 0, 0)])
        self.assertEqual(pixels.writes, 3)

    def test_close_preserves_supply_that_was_already_on(self):
        power = FakePower(True)
        rgb = self.module.RGBLEDs(power, pixel_factory=FakePixels)

        rgb.open()
        rgb.close()

        self.assertTrue(power.enabled)
        self.assertEqual(power.states, [])

    def test_brightness_and_two_position_shape_are_enforced(self):
        rgb = self.module.RGBLEDs(FakePower(), pixel_factory=FakePixels, max_component=16)
        rgb.open()

        with self.assertRaisesRegex(ValueError, "0..16"):
            rgb.set(((17, 0, 0), (0, 0, 0)))
        with self.assertRaisesRegex(ValueError, "two RGB"):
            rgb.set(((1, 2, 3),))

    def test_open_restores_supply_if_pixel_setup_fails(self):
        power = FakePower(False)
        cause = RuntimeError("pixel setup failed")
        rgb = self.module.RGBLEDs(
            power,
            pixel_factory=lambda: (_ for _ in ()).throw(cause),
        )

        with self.assertRaisesRegex(RuntimeError, "pixel setup failed"):
            rgb.open()

        self.assertFalse(power.enabled)
        self.assertEqual(power.states, [True, False])

    def test_close_restores_supply_after_clear_failure(self):
        power = FakePower(False)
        pixels = FakePixels()
        rgb = self.module.RGBLEDs(power, pixel_factory=lambda: pixels)
        rgb.open()
        pixels.write_error = OSError("bitstream failed")

        with self.assertRaisesRegex(OSError, "bitstream failed"):
            rgb.close()

        self.assertFalse(power.enabled)

    def test_closed_rgb_rejects_writes(self):
        rgb = self.module.RGBLEDs(FakePower(), pixel_factory=FakePixels)

        with self.assertRaisesRegex(RuntimeError, "not open"):
            rgb.set(((0, 0, 0), (0, 0, 0)))


if __name__ == "__main__":
    unittest.main()
