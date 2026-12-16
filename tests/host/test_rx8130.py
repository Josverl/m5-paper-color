# SPDX-License-Identifier: MIT

import importlib.util
import sys
import types
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "rx8130.py"


class FakeI2C:
    def __init__(self):
        self.registers = {}
        self.reads = []
        self.writes = []
        self.write_error_at = None

    def readfrom_mem(self, addr, reg, length):
        self.reads.append((addr, reg, length))
        return bytes(self.registers.get(reg + offset, 0) for offset in range(length))

    def writeto_mem(self, addr, reg, data):
        if self.write_error_at == (reg, len(self.writes)):
            raise OSError("forced write error")
        self.writes.append((addr, reg, bytes(data)))
        for offset, value in enumerate(data):
            self.registers[reg + offset] = value


class RX8130Tests(unittest.TestCase):
    def load_module(self):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        sys.modules["micropython"] = micropython
        spec = importlib.util.spec_from_file_location("rx8130_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        self.module = self.load_module()
        self.bus = FakeI2C()
        self.rtc = self.module.RX8130(self.bus)

    def tearDown(self):
        sys.modules.pop("micropython", None)

    def seed_time(self, values):
        for reg, value in zip(range(self.module.REG_TIME, self.module.REG_TIME + 7), values):
            self.bus.registers[reg] = value
        self.bus.registers[self.module.REG_CENTURY] = 0x20

    def test_constructor_has_no_i2c_side_effects(self):
        self.assertEqual(self.bus.reads, [])
        self.assertEqual(self.bus.writes, [])

    def test_valid_datetime_is_decoded_and_checked(self):
        self.seed_time((0x56, 0x34, 0x12, 0x40, 0x31, 0x12, 0x26))

        self.assertEqual(
            self.rtc.datetime(),
            (2026, 12, 31, 6, 12, 34, 56, 0),
        )

    def test_voltage_loss_is_reported_instead_of_returning_time(self):
        self.seed_time((0, 0, 0, 1, 1, 1, 0x00))
        self.bus.registers[self.module.REG_FLAG] = self.module.FLAG_VOLTAGE_LOSS

        with self.assertRaisesRegex(self.module.InvalidTimeError, "invalid or stopped"):
            self.rtc.datetime()

    def test_set_datetime_preserves_non_stop_control_bits(self):
        self.bus.registers[self.module.REG_CONTROL0] = 0x0A

        self.rtc.set_datetime((2028, 2, 29, 1, 23, 59, 58, 0))

        self.assertEqual(
            bytes(self.bus.registers[self.module.REG_TIME + i] for i in range(7)),
            b"\x58\x59\x23\x02\x29\x02\x28",
        )
        self.assertEqual(self.bus.registers[self.module.REG_CENTURY], 0x20)
        self.assertEqual(self.bus.registers[self.module.REG_CONTROL0], 0x0A)
        self.assertEqual(self.bus.registers[self.module.REG_FLAG], 0xFD)
        self.assertNotIn(0x1F, (reg for _, reg, _ in self.bus.writes))

    def test_set_datetime_preserves_already_stopped_clock(self):
        self.bus.registers[self.module.REG_CONTROL0] = 0x41

        self.rtc.set_datetime((2026, 12, 16, 2, 0, 0, 0, 0))

        self.assertEqual(self.bus.registers[self.module.REG_CONTROL0], 0x41)

    def test_set_datetime_rejects_invalid_calendar_without_writes(self):
        with self.assertRaisesRegex(ValueError, "day is invalid"):
            self.rtc.set_datetime((2027, 2, 29, 0, 12, 0, 0, 0))

        self.assertEqual(self.bus.writes, [])

    def test_leap_year_and_month_end_values_round_trip(self):
        for value, encoded in (
            ((2028, 2, 29, 1, 23, 59, 58, 0), b"\x58\x59\x23\x02\x29\x02\x28"),
            ((2026, 12, 31, 3, 23, 59, 59, 0), b"\x59\x59\x23\x08\x31\x12\x26"),
        ):
            self.bus.writes.clear()
            self.rtc.set_datetime(value)
            self.bus.registers[self.module.REG_FLAG] = 0
            self.assertEqual(
                bytes(self.bus.registers[self.module.REG_TIME + i] for i in range(7)),
                encoded,
            )
            self.assertEqual(self.rtc.datetime(), value)

    def test_set_datetime_restores_stop_after_write_failure(self):
        self.bus.registers[self.module.REG_CONTROL0] = 0x01
        self.bus.write_error_at = (self.module.REG_TIME, 1)

        with self.assertRaisesRegex(OSError, "register 0x10"):
            self.rtc.set_datetime((2026, 12, 15, 1, 12, 0, 0, 0))

        self.assertEqual(self.bus.registers[self.module.REG_CONTROL0], 0x01)

    def test_alarm_uses_safe_disable_write_enable_sequence(self):
        self.bus.registers[self.module.REG_CONTROL0] = 0x01
        self.bus.registers[self.module.REG_EXTENSION] = 0xA0

        self.rtc.set_alarm(minute=15, hour=6, day=20)

        self.assertEqual(
            bytes(self.bus.registers[self.module.REG_ALARM + i] for i in range(3)),
            b"\x15\x06\x20",
        )
        self.assertEqual(self.bus.registers[self.module.REG_EXTENSION], 0xA8)
        self.assertEqual(self.bus.registers[self.module.REG_CONTROL0], 0x09)
        control_writes = [value[0] for _, reg, value in self.bus.writes if reg == self.module.REG_CONTROL0]
        self.assertEqual(control_writes, [0x09])

    def test_clear_alarm_preserves_other_control_bits(self):
        self.bus.registers[self.module.REG_CONTROL0] = 0x19

        self.rtc.clear_alarm()

        self.assertEqual(self.bus.registers[self.module.REG_CONTROL0], 0x11)
        self.assertEqual(
            bytes(self.bus.registers[self.module.REG_ALARM + i] for i in range(3)),
            b"\x80\x80\x80",
        )
        self.assertEqual(self.bus.registers[self.module.REG_FLAG], 0xB7)

    def test_alarm_restore_preserves_unrelated_fields_and_clears_only_alarm_flag(self):
        self.bus.registers.update({0x17: 0x12, 0x18: 0x06, 0x19: 0x80, 0x1C: 0xA8, 0x1E: 0x01})
        state = self.rtc.alarm_state()
        self.rtc.set_alarm(minute=13)
        self.bus.registers[0x1C] |= 0x02
        self.bus.registers[0x1E] |= 0x10
        self.rtc.restore_alarm(state)
        self.assertEqual(self.rtc.alarm_state(), b"\x12\x06\x80\xaa\x11")
        self.assertEqual(self.bus.registers[0x1D], 0xB7)
        self.assertNotIn(0x1F, (reg for _, reg, _ in self.bus.writes))

    def test_pending_alarm_is_not_silently_discarded_by_snapshot(self):
        self.bus.registers[0x1D] = self.module.FLAG_ALARM
        with self.assertRaisesRegex(RuntimeError, "pending RTC alarm"):
            self.rtc.alarm_state()
        self.assertEqual(self.bus.writes, [])

    def test_alarm_rejects_date_and_weekday_together(self):
        with self.assertRaisesRegex(ValueError, "date or weekday"):
            self.rtc.set_alarm(day=2, weekday=2)

        self.assertEqual(self.bus.writes, [])


if __name__ == "__main__":
    unittest.main()
