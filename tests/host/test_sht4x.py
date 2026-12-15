import importlib.util
import sys
import types
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[2] / "romfs" / "lib" / "sht4x.py"


class FakeI2C:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.writes = []
        self.write_error = None
        self.read_error = None

    def writeto(self, addr, data):
        if self.write_error is not None:
            raise self.write_error
        self.writes.append((addr, bytes(data)))

    def readfrom(self, addr, length):
        if self.read_error is not None:
            raise self.read_error
        if not self.responses:
            raise AssertionError("unexpected read")
        return self.responses.pop(0)


class Clock:
    now = 0

    @classmethod
    def sleep_ms(cls, value):
        cls.now += value

    @classmethod
    def ticks_ms(cls):
        return cls.now

    @staticmethod
    def ticks_diff(end, start):
        return end - start


def crc8(data):
    crc = 0xFF
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else crc << 1
    return crc & 0xFF


def response(temperature, humidity):
    temp = temperature.to_bytes(2, "big")
    rh = humidity.to_bytes(2, "big")
    return temp + bytes((crc8(temp),)) + rh + bytes((crc8(rh),))


class SHT4XTests(unittest.TestCase):
    def load_module(self):
        micropython = types.ModuleType("micropython")
        micropython.const = lambda value: value
        sys.modules["micropython"] = micropython
        spec = importlib.util.spec_from_file_location("sht4x_test", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self):
        Clock.now = 0
        self.module = self.load_module()

    def tearDown(self):
        sys.modules.pop("micropython", None)

    def sensor(self, bus):
        return self.module.SHT4X(
            bus,
            sleep_ms=Clock.sleep_ms,
            ticks_ms=Clock.ticks_ms,
            ticks_diff=Clock.ticks_diff,
        )

    def test_construction_has_no_i2c_side_effect(self):
        bus = FakeI2C()
        self.sensor(bus)

        self.assertEqual(bus.writes, [])

    def test_high_precision_measurement_validates_and_converts_crc_data(self):
        bus = FakeI2C([response(0x8000, 0x8000)])
        sensor = self.sensor(bus)

        temperature, humidity = sensor.measure()

        self.assertAlmostEqual(temperature, 42.5013, places=3)
        self.assertAlmostEqual(humidity, 56.5010, places=3)
        self.assertEqual(bus.writes, [(0x44, b"\xfd")])
        self.assertEqual(Clock.now, 10)

    def test_invalid_measurement_crc_is_rejected(self):
        data = bytearray(response(0x8000, 0x8000))
        data[2] ^= 1
        sensor = self.sensor(FakeI2C([bytes(data)]))

        with self.assertRaisesRegex(RuntimeError, "CRC mismatch"):
            sensor.measure()

    def test_missing_sensor_reports_command_and_address_once(self):
        cause = OSError("ENODEV")
        bus = FakeI2C()
        bus.write_error = cause
        sensor = self.sensor(bus)

        with self.assertRaisesRegex(OSError, "command 0xfd failed at 0x44") as cm:
            sensor.measure()

        self.assertIs(cm.exception.__cause__, cause)
        self.assertEqual(bus.writes, [])

    def test_serial_number_uses_both_crc_pairs(self):
        serial = response(0x1234, 0x5678)
        bus = FakeI2C([serial])
        sensor = self.sensor(bus)

        self.assertEqual(sensor.serial_number(), 0x12345678)
        self.assertEqual(bus.writes, [(0x44, b"\x89")])

    def test_heater_requires_explicit_opt_in(self):
        sensor = self.sensor(FakeI2C([response(0, 0)]))

        with self.assertRaisesRegex(RuntimeError, "allow_heater=True"):
            sensor.measure_heated()

    def test_heater_is_bounded_to_known_command_and_ten_percent_duty(self):
        bus = FakeI2C([response(0, 0), response(0, 0)])
        sensor = self.sensor(bus)

        sensor.measure_heated(
            power=self.module.HEATER_POWER_LOW,
            duration_ms=self.module.HEATER_DURATION_100MS,
            allow_heater=True,
        )
        with self.assertRaisesRegex(RuntimeError, "10% duty cycle"):
            sensor.measure_heated(
                power=self.module.HEATER_POWER_LOW,
                duration_ms=self.module.HEATER_DURATION_100MS,
                allow_heater=True,
            )

        Clock.now += 890
        sensor.measure_heated(
            power=self.module.HEATER_POWER_LOW,
            duration_ms=self.module.HEATER_DURATION_100MS,
            allow_heater=True,
        )
        self.assertEqual(bus.writes, [(0x44, b"\x15"), (0x44, b"\x15")])

    def test_arbitrary_heater_command_is_rejected(self):
        sensor = self.sensor(FakeI2C())

        with self.assertRaisesRegex(ValueError, "unsupported heater"):
            sensor.measure_heated(power=99, allow_heater=True)


if __name__ == "__main__":
    unittest.main()
