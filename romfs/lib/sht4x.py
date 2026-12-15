# SPDX-FileCopyrightText: 2017 Scott Shawcroft, written for Adafruit Industries
# SPDX-FileCopyrightText: Copyright (c) 2021 ladyada for Adafruit
# SPDX-License-Identifier: MIT

"""Dependency-free SHT4x measurements for injected MicroPython I2C."""

from micropython import const


DEFAULT_ADDR = const(0x44)

SERIAL_NUMBER = const(0x89)
RESET = const(0x94)

HIGH_PRECISION = const(0xFD)
MEDIUM_PRECISION = const(0xF6)
LOW_PRECISION = const(0xE0)

HEATER_POWER_LOW = const(0)
HEATER_POWER_MEDIUM = const(1)
HEATER_POWER_HIGH = const(2)
HEATER_DURATION_100MS = const(100)
HEATER_DURATION_1S = const(1000)

_NO_HEATER_DELAYS = {
    HIGH_PRECISION: 10,
    MEDIUM_PRECISION: 5,
    LOW_PRECISION: 2,
}
_HEATER_COMMANDS = {
    (HEATER_POWER_HIGH, HEATER_DURATION_1S): 0x39,
    (HEATER_POWER_HIGH, HEATER_DURATION_100MS): 0x32,
    (HEATER_POWER_MEDIUM, HEATER_DURATION_1S): 0x2F,
    (HEATER_POWER_MEDIUM, HEATER_DURATION_100MS): 0x24,
    (HEATER_POWER_LOW, HEATER_DURATION_1S): 0x1E,
    (HEATER_POWER_LOW, HEATER_DURATION_100MS): 0x15,
}


class SHT4X:
    """Measure SHT4x temperature and humidity without owning the I2C bus."""

    def __init__(
        self,
        i2c,
        addr=DEFAULT_ADDR,
        sleep_ms=None,
        ticks_ms=None,
        ticks_diff=None,
    ):
        if not 0 <= int(addr) <= 0x7F:
            raise ValueError("addr must be 0..127")
        if sleep_ms is None or ticks_ms is None or ticks_diff is None:
            from time import sleep_ms as default_sleep
            from time import ticks_ms as default_ticks
            from time import ticks_diff as default_diff

            sleep_ms = sleep_ms or default_sleep
            ticks_ms = ticks_ms or default_ticks
            ticks_diff = ticks_diff or default_diff

        self.i2c = i2c
        self.addr = int(addr)
        self._sleep_ms = sleep_ms
        self._ticks_ms = ticks_ms
        self._ticks_diff = ticks_diff
        self._last_heater_at = None
        self._last_heater_period_ms = 0

    def reset(self):
        self._write(RESET)
        self._sleep_ms(1)

    def serial_number(self):
        self._write(SERIAL_NUMBER)
        self._sleep_ms(10)
        data = self._read(6)
        self._verify_pair_crc(data)
        return (
            (data[0] << 24)
            | (data[1] << 16)
            | (data[3] << 8)
            | data[4]
        )

    def measure(self, precision=HIGH_PRECISION):
        if precision not in _NO_HEATER_DELAYS:
            raise ValueError("unsupported measurement precision")
        return self._measure(precision, _NO_HEATER_DELAYS[precision])

    def measure_heated(
        self,
        power=HEATER_POWER_LOW,
        duration_ms=HEATER_DURATION_100MS,
        allow_heater=False,
    ):
        if allow_heater is not True:
            raise RuntimeError("heater use requires allow_heater=True")
        command = _HEATER_COMMANDS.get((power, duration_ms))
        if command is None:
            raise ValueError("unsupported heater power or duration")

        now = self._ticks_ms()
        if self._last_heater_at is not None:
            elapsed = self._ticks_diff(now, self._last_heater_at)
            if elapsed < self._last_heater_period_ms:
                raise RuntimeError("SHT4x heater would exceed 10% duty cycle")

        self._last_heater_at = now
        self._last_heater_period_ms = duration_ms * 10
        return self._measure(command, duration_ms + 10)

    def _measure(self, command, delay_ms):
        self._write(command)
        self._sleep_ms(delay_ms)
        data = self._read(6)
        self._verify_pair_crc(data)
        temperature = -45.0 + 175.0 * ((data[0] << 8) | data[1]) / 65535.0
        humidity = -6.0 + 125.0 * ((data[3] << 8) | data[4]) / 65535.0
        humidity = max(0.0, min(100.0, humidity))
        return temperature, humidity

    def _write(self, command):
        try:
            self.i2c.writeto(self.addr, bytes((command,)))
        except OSError as error:
            raise OSError(
                "sht4x command 0x%02x failed at 0x%02x: %s"
                % (command, self.addr, error)
            ) from error

    def _read(self, length):
        try:
            return self.i2c.readfrom(self.addr, length)
        except OSError as error:
            raise OSError(
                "sht4x read failed at 0x%02x: %s" % (self.addr, error)
            ) from error

    @classmethod
    def _verify_pair_crc(cls, data):
        if len(data) != 6:
            raise RuntimeError("sht4x response must contain 6 bytes")
        if crc8(data[0:2]) != data[2] or crc8(data[3:5]) != data[5]:
            raise RuntimeError("sht4x response CRC mismatch")


def crc8(data):
    crc = 0xFF
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else crc << 1
    return crc & 0xFF
