import importlib.util
import sys
import types
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "papercolor.py"


class Resource:
    def __init__(self, cleanup_error=None):
        self.cleanup_error = cleanup_error
        self.cleanup_calls = 0

    def deinit(self):
        self.cleanup_calls += 1
        if self.cleanup_error is not None:
            raise self.cleanup_error


class BoardIntegrationTests(unittest.TestCase):
    def load_module(self, machine=None):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        sys.modules["micropython"] = micropython
        if machine is None:
            sys.modules.pop("machine", None)
        else:
            sys.modules["machine"] = machine

        spec = importlib.util.spec_from_file_location("papercolor_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def tearDown(self):
        sys.modules.pop("micropython", None)
        sys.modules.pop("machine", None)
        sys.modules.pop("ed2208_native", None)

    def test_import_has_no_hardware_side_effects(self):
        module = self.load_module()

        self.assertEqual(module.BOARD, "M5STACK_PAPERCOLOR")
        self.assertNotIn("machine", sys.modules)

    def test_default_buses_are_lazy_and_shared(self):
        created = {"i2c": [], "spi": []}
        machine = types.ModuleType("machine")

        def make_i2c(bus, freq):
            resource = Resource()
            created["i2c"].append((bus, freq, resource))
            return resource

        machine.I2C = make_i2c
        ed2208 = types.ModuleType("ed2208_native")

        def make_spi():
            resource = Resource()
            created["spi"].append(resource)
            return resource

        ed2208.sd_spi = make_spi
        sys.modules["ed2208_native"] = ed2208
        module = self.load_module(machine)

        i2c = module.i2c()
        spi = module.spi()

        self.assertIs(module.i2c(), i2c)
        self.assertIs(module.spi(), spi)
        self.assertEqual(created["i2c"][0][:2], (0, 100_000))
        self.assertEqual(len(created["i2c"]), 1)
        self.assertEqual(len(created["spi"]), 1)

    def test_injected_resources_are_reused_but_not_released(self):
        module = self.load_module()
        injected_i2c = Resource()
        injected_spi = Resource()
        injected_power = Resource()
        board = module.Board(i2c=injected_i2c, spi=injected_spi, power=injected_power)

        self.assertIs(board.i2c(), injected_i2c)
        self.assertIs(board.spi(), injected_spi)
        self.assertIs(board.power(), injected_power)
        board.close()
        self.assertIs(board.i2c(), injected_i2c)
        self.assertIs(board.spi(), injected_spi)
        self.assertIs(board.power(), injected_power)
        self.assertEqual(injected_i2c.cleanup_calls, 0)
        self.assertEqual(injected_spi.cleanup_calls, 0)
        self.assertEqual(injected_power.cleanup_calls, 0)

    def test_power_factory_receives_shared_i2c_and_owned_resources_are_released(self):
        module = self.load_module()
        i2c = Resource()
        power = Resource()
        factory_i2c = []
        board = module.Board(
            i2c=i2c,
            i2c_factory=lambda: self.fail("injected I2C was recreated"),
            spi_factory=lambda: Resource(),
            power_factory=lambda bus: factory_i2c.append(bus) or power,
        )

        self.assertIs(board.power(), power)
        self.assertIs(board.power(), power)
        self.assertEqual(factory_i2c, [i2c])
        owned_spi = board.spi()
        board.close()

        self.assertEqual(power.cleanup_calls, 1)
        self.assertEqual(owned_spi.cleanup_calls, 1)
        self.assertEqual(i2c.cleanup_calls, 0)

    def test_default_power_factory_uses_shared_i2c(self):
        module = self.load_module()
        i2c = Resource()
        power = Resource()
        created = []

        m5pm1 = types.ModuleType("m5pm1")
        m5pm1.M5PM1 = lambda bus: created.append(bus) or power
        sys.modules["m5pm1"] = m5pm1
        board = module.Board(i2c=i2c)

        self.assertIs(board.power(), power)
        self.assertIs(board.power(), power)
        self.assertEqual(created, [i2c])
        board.close()
        self.assertEqual(power.cleanup_calls, 1)
        sys.modules.pop("m5pm1", None)

    def test_factory_failure_reports_resource_and_cause(self):
        module = self.load_module()
        cause = OSError("bus unavailable")
        board = module.Board(i2c_factory=lambda: (_ for _ in ()).throw(cause))

        with self.assertRaisesRegex(RuntimeError, "I2C creation failed.*bus unavailable") as cm:
            board.i2c()

        self.assertIs(cm.exception.__cause__, cause)

    def test_power_failure_releases_only_i2c_created_for_that_attempt(self):
        module = self.load_module()
        i2c = Resource()
        cause = OSError("controller unavailable")
        board = module.Board(
            i2c_factory=lambda: i2c,
            power_factory=lambda bus: (_ for _ in ()).throw(cause),
        )

        with self.assertRaisesRegex(
            RuntimeError, "power controller creation failed.*controller unavailable"
        ) as cm:
            board.power()

        self.assertIs(cm.exception.__cause__, cause)
        self.assertEqual(i2c.cleanup_calls, 1)

    def test_power_failure_leaves_preexisting_i2c_available(self):
        module = self.load_module()
        i2c = Resource()
        board = module.Board(
            i2c=i2c,
            power_factory=lambda bus: (_ for _ in ()).throw(OSError("unavailable")),
        )

        with self.assertRaises(RuntimeError):
            board.power()

        self.assertIs(board.i2c(), i2c)
        self.assertEqual(i2c.cleanup_calls, 0)

    def test_cleanup_reports_failure_after_releasing_other_owned_resources(self):
        module = self.load_module()
        spi = Resource(OSError("SPI stuck"))
        i2c = Resource()
        board = module.Board(i2c_factory=lambda: i2c, spi_factory=lambda: spi)
        board.i2c()
        board.spi()

        with self.assertRaisesRegex(RuntimeError, "SPI: SPI stuck"):
            board.close()

        self.assertEqual(spi.cleanup_calls, 1)
        self.assertEqual(i2c.cleanup_calls, 1)


if __name__ == "__main__":
    unittest.main()
