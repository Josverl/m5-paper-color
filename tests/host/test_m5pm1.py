# SPDX-License-Identifier: MIT

import importlib.util
import sys
import types
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "m5pm1.py"


class FakeI2C:
    def __init__(self, wake_error=None):
        self.registers = {}
        self.wake_error = wake_error
        self.writes = []
        self.reads = []
        self.wake_attempts = 0
        self.read_error = None
        self.write_error = None

    def writeto(self, addr, data):
        self.wake_attempts += 1
        if self.wake_error is not None:
            raise self.wake_error

    def readfrom_mem(self, addr, reg, length):
        self.reads.append((addr, reg, length))
        if self.read_error is not None:
            raise self.read_error
        return bytes(self.registers.get(reg + offset, 0) for offset in range(length))

    def writeto_mem(self, addr, reg, data):
        if self.write_error is not None:
            raise self.write_error
        self.writes.append((addr, reg, bytes(data)))
        for offset, value in enumerate(data):
            self.registers[reg + offset] = value


class M5PM1Tests(unittest.TestCase):
    def load_module(self):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        time = types.ModuleType("time")
        self.delays = []
        time.sleep_ms = lambda value: self.delays.append(("ms", value))
        time.sleep_us = lambda value: self.delays.append(("us", value))
        sys.modules["micropython"] = micropython
        sys.modules["time"] = time
        spec = importlib.util.spec_from_file_location("m5pm1_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.module = self.load_module()

    def tearDown(self):
        sys.modules.pop("micropython", None)
        sys.modules.pop("time", None)

    def test_constructor_only_ignores_documented_wake_nack(self):
        bus = FakeI2C(OSError("NACK while sleeping"))

        controller = self.module.M5PM1(bus)

        self.assertEqual(bus.wake_attempts, 1)
        self.assertIn(("ms", 10), self.delays)
        self.assertEqual(controller.addr, 0x6E)

    def test_rtc_wake_preserves_other_pins_and_restores_owned_fields(self):
        bus = FakeI2C()
        bus.registers.update({0x10: 0x1F, 0x14: 0xAA, 0x16: 0xFF, 0x18: 0x18, 0x19: 0x1F})
        controller = self.module.M5PM1(bus)
        state = controller.prepare_rtc_wake()
        self.assertEqual(bus.registers[0x10], 0x1B)
        self.assertEqual(bus.registers[0x14], 0x9A)
        self.assertEqual(bus.registers[0x16], 0xEF)
        self.assertEqual(bus.registers[0x18], 0x1C)
        self.assertEqual(bus.registers[0x19], 0x1B)
        controller.restore_rtc_wake(state)
        self.assertEqual(tuple(bus.registers[r] for r in (0x10, 0x14, 0x16, 0x18, 0x19)), tuple(state))
        self.assertNotIn(0x0C, (reg for _, reg, _ in bus.writes))

    def test_rtc_wake_refuses_shared_pyg0_interrupt_without_writes(self):
        bus = FakeI2C()
        bus.registers[0x18] = 1
        controller = self.module.M5PM1(bus)
        with self.assertRaisesRegex(RuntimeError, "conflicts"):
            controller.prepare_rtc_wake()
        self.assertEqual(bus.writes, [])

    def test_partial_rtc_wake_write_failure_rolls_back_before_reporting_error(self):
        bus = FakeI2C()
        registers = (0x10, 0x14, 0x16, 0x18, 0x19)
        original = (0x1F, 0xAA, 0xFF, 0, 0x1F)
        bus.registers.update(zip(registers, original))
        write = bus.writeto_mem
        failed = False

        def fail_once(addr, reg, data):
            nonlocal failed
            if reg == 0x16 and not failed:
                failed = True
                raise OSError("injected RTC wake failure")
            write(addr, reg, data)

        bus.writeto_mem = fail_once
        controller = self.module.M5PM1(bus)
        with self.assertRaisesRegex(OSError, "injected RTC wake failure"):
            controller.prepare_rtc_wake()
        self.assertEqual(tuple(bus.registers[reg] for reg in registers), original)

    def test_status_and_identity_are_read_only(self):
        bus = FakeI2C()
        bus.registers.update({0x00: 1, 0x01: 2, 0x02: 3, 0x03: 4, 0x04: 5, 0x06: 0x0F})
        controller = self.module.M5PM1(bus)

        self.assertEqual(controller.get_device_info(), (1, 2, 3, 4))
        self.assertEqual(controller.get_power_source(), 5)
        self.assertTrue(controller.is_charging_enabled())
        self.assertTrue(controller.is_dcdc_enabled())
        self.assertTrue(controller.is_rgb_power_enabled())
        self.assertTrue(controller.is_grove_power_enabled())
        self.assertEqual(bus.writes, [])

    def test_rgb_power_preserves_unrelated_configuration_bits(self):
        bus = FakeI2C()
        bus.registers[self.module.REG_PWR_CFG] = 0xFF
        controller = self.module.M5PM1(bus)

        previous = controller.set_rgb_power(False)

        self.assertTrue(previous)
        self.assertEqual(bus.registers[self.module.REG_PWR_CFG], 0xFF & ~self.module.PWR_LDO)
        self.assertEqual(bus.writes[-1][1:], (self.module.REG_PWR_CFG, b"\xfb"))

    def test_display_power_disables_before_mode_and_preserves_other_bits(self):
        bus = FakeI2C()
        bus.registers[self.module.REG_GPIO_OUT] = 0x1F
        bus.registers[self.module.REG_GPIO_MODE] = 0x1E
        controller = self.module.M5PM1(bus)

        previous = controller.set_display_power(False)

        self.assertTrue(previous)
        self.assertEqual(bus.writes[-2][1:], (self.module.REG_GPIO_OUT, b"\x1e"))
        self.assertEqual(bus.writes[-1][1:], (self.module.REG_GPIO_MODE, b"\x1f"))
        self.assertEqual(bus.registers[self.module.REG_GPIO_OUT], 0x1E)

    def test_sd_power_enable_sets_mode_before_output(self):
        bus = FakeI2C()
        bus.registers[self.module.REG_GPIO_OUT] = 0x00
        bus.registers[self.module.REG_GPIO_MODE] = 0x00
        controller = self.module.M5PM1(bus)

        previous = controller.set_sd_power(True)

        self.assertFalse(previous)
        self.assertEqual(bus.writes[-2][1:], (self.module.REG_GPIO_MODE, b"\x08"))
        self.assertEqual(bus.writes[-1][1:], (self.module.REG_GPIO_OUT, b"\x08"))

    def test_display_enable_drives_high_instead_of_leaving_open_drain(self):
        bus = FakeI2C()
        bus.registers[self.module.REG_GPIO_OUT] = 0x01
        bus.registers[self.module.REG_GPIO_MODE] = 0x09
        bus.registers[0x13] = 0x1F
        controller = self.module.M5PM1(bus)

        self.assertTrue(controller.set_display_power(True))

        self.assertEqual(bus.registers[0x13], 0x1E)
        self.assertEqual(bus.registers[self.module.REG_GPIO_OUT], 0x01)
        self.assertEqual(bus.registers[self.module.REG_GPIO_MODE], 0x09)

    def test_sd_detect_prepares_active_low_input_and_restores_exact_state(self):
        bus = FakeI2C()
        bus.registers[self.module.REG_GPIO_MODE] = 0x12
        bus.registers[self.module.REG_GPIO_OUT] = 0x00
        bus.registers[self.module.REG_GPIO_PULL] = 0x08
        bus.registers[self.module.REG_GPIO_IN] = 0x00
        controller = self.module.M5PM1(bus)

        saved = controller.prepare_sd_detect()

        self.assertEqual(saved, (True, 2, False, True))
        self.assertTrue(controller.is_sd_present())
        self.assertFalse(controller._read(self.module.REG_GPIO_MODE, 1)[0] & 0x02)
        self.assertTrue(controller._read(self.module.REG_GPIO_OUT, 1)[0] & 0x10)

        controller.restore_sd_detect(saved)
        self.assertEqual(bus.registers[self.module.REG_GPIO_MODE], 0x12)
        self.assertEqual(bus.registers[self.module.REG_GPIO_PULL], 0x08)
        self.assertEqual(bus.registers[self.module.REG_GPIO_OUT], 0x00)

    def test_read_failure_is_not_retried_or_converted_to_success(self):
        cause = OSError("missing ACK")
        bus = FakeI2C()
        bus.read_error = cause
        controller = self.module.M5PM1(bus)

        with self.assertRaisesRegex(OSError, "read failed at 0x6e register 0x06: missing ACK") as cm:
            controller.get_power_config()

        self.assertIs(cm.exception.__cause__, cause)
        self.assertEqual(bus.reads, [(0x6E, 0x06, 1)])

    def test_write_failure_reports_register_and_preserves_exception(self):
        cause = OSError("bus busy")
        bus = FakeI2C()
        bus.registers[self.module.REG_PWR_CFG] = 0x00
        controller = self.module.M5PM1(bus)
        bus.write_error = cause

        with self.assertRaisesRegex(OSError, "write failed at 0x6e register 0x06: bus busy") as cm:
            controller.set_rgb_power(True)

        self.assertIs(cm.exception.__cause__, cause)
        self.assertEqual(len(bus.writes), 0)

    def test_close_rejects_later_transactions(self):
        controller = self.module.M5PM1(FakeI2C())
        controller.close()

        with self.assertRaisesRegex(RuntimeError, "controller is closed"):
            controller.get_power_config()

    def test_only_strict_boolean_values_are_accepted(self):
        controller = self.module.M5PM1(FakeI2C())

        with self.assertRaisesRegex(ValueError, "enabled must be bool"):
            controller.set_rgb_power(2)


if __name__ == "__main__":
    unittest.main()
