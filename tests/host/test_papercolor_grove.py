import importlib.util
import sys
import types
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor_grove.py"


class FakePower:
    def __init__(self, enabled=False):
        self.enabled = enabled
        self.states = []

    def is_grove_power_enabled(self):
        return self.enabled

    def set_grove_power(self, enabled):
        previous = self.enabled
        self.enabled = enabled
        self.states.append(enabled)
        return previous


class FakeBus:
    def __init__(self):
        self.releases = 0

    def deinit(self):
        self.releases += 1


class GroveTests(unittest.TestCase):
    def load_module(self):
        spec = importlib.util.spec_from_file_location("papercolor_grove_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.module = self.load_module()

    def test_construction_does_not_create_bus_or_change_supply(self):
        created = []
        power = FakePower()
        self.module.Grove(
            power,
            i2c_factory=lambda: created.append(True) or FakeBus(),
        )

        self.assertEqual(created, [])
        self.assertEqual(power.states, [])

    def test_unpowered_open_uses_owned_bus_without_changing_supply(self):
        power = FakePower(False)
        bus = FakeBus()
        grove = self.module.Grove(power, i2c_factory=lambda: bus)

        grove.open()
        self.assertIs(grove.i2c, bus)
        grove.close()

        self.assertEqual(power.states, [])
        self.assertEqual(bus.releases, 1)

    def test_enabling_power_requires_fixture_identifier(self):
        grove = self.module.Grove(FakePower(), i2c_factory=FakeBus)

        with self.assertRaisesRegex(ValueError, "known fixture"):
            grove.open(power_on=True)

    def test_fixture_enable_and_close_restore_original_supply(self):
        power = FakePower(False)
        bus = FakeBus()
        grove = self.module.Grove(power, i2c_factory=lambda: bus).open(
            power_on=True,
            fixture="3.3V-safe I2C loopback",
        )

        self.assertEqual(grove.fixture, "3.3V-safe I2C loopback")
        grove.close()

        self.assertEqual(power.states, [True, False])
        self.assertEqual(bus.releases, 1)

    def test_injected_bus_is_never_released(self):
        power = FakePower(True)
        bus = FakeBus()
        grove = self.module.Grove(power, i2c=bus).open()

        grove.close()

        self.assertEqual(bus.releases, 0)
        self.assertEqual(power.states, [])

    def test_open_failure_restores_owned_bus_without_energizing_port(self):
        power = FakePower(False)
        bus = FakeBus()

        def fail_power(enabled):
            raise OSError("PMIC unavailable")

        power.set_grove_power = fail_power
        grove = self.module.Grove(power, i2c_factory=lambda: bus)

        with self.assertRaisesRegex(OSError, "PMIC unavailable"):
            grove.open(power_on=True, fixture="known fixture")

        self.assertEqual(bus.releases, 1)


if __name__ == "__main__":
    unittest.main()
