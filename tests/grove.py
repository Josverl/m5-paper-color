# SPDX-License-Identifier: MIT

"""Device test: approved 5 V-input BMP180 breakout, no external power.

Compensation adapted from robert-hh/BMP085_BMP180, bmp085.py at
d9f8bc30dcea89c20390a8fb90b13893284a8389, for oversampling zero only.

Copyright (c) 2014 Sebastian Plamauer

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import struct
import time
import unittest

import papercolor
from machine import I2C
from papercolor_grove import Grove
from rx8130 import RX8130
from sht4x import SHT4X


def _compensate(calibration, raw_temperature, raw_pressure):
    ac1, ac2, ac3, ac4, ac5, ac6, b1, b2, _mb, mc, md = calibration
    x1 = ((raw_temperature - ac6) * ac5) >> 15
    b5 = x1 + (mc << 11) // (x1 + md)
    temperature = ((b5 + 8) >> 4) / 10
    b6 = b5 - 4000
    x1 = (b2 * ((b6 * b6) >> 12)) >> 11
    x2 = (ac2 * b6) >> 11
    b3 = (ac1 * 4 + x1 + x2 + 2) >> 2
    x1 = (ac3 * b6) >> 13
    x2 = (b1 * ((b6 * b6) >> 12)) >> 16
    x3 = (x1 + x2 + 2) >> 2
    b4 = (ac4 * (x3 + 32768)) >> 15
    b7 = (raw_pressure - b3) * 50000
    pressure = (b7 * 2) // b4
    x1 = (((pressure >> 8) * (pressure >> 8)) * 3038) >> 16
    x2 = (-7357 * pressure) // 65536
    pressure += (x1 + x2 + 3791) // 16
    return temperature, pressure


class GroveTests(unittest.TestCase):
    def test_datasheet_compensation(self):
        calibration = (408, -72, -14383, 32741, 32757, 23153, 6190, 4, -32768, -8711, 2868)
        self.assertEqual(_compensate(calibration, 27898, 23843), (15.0, 69964))

    def test_external_bmp180_and_internal_bus(self):
        power = papercolor.power()
        original_power = power.get_power_config()
        assert not power.is_grove_power_enabled()
        grove = Grove(power, i2c_factory=lambda: I2C(1, freq=100000))
        try:
            grove.open(power_on=True, fixture="approved 5 V-input BMP180 breakout; external supply disconnected")
            assert power.is_grove_power_enabled()
            time.sleep_ms(100)
            print("external bus", grove.i2c)
            addresses = grove.i2c.scan()
            print("external addresses", [hex(address) for address in addresses])
            assert 0x77 in addresses, "BMP180 did not acknowledge at 0x77"
            bus = grove.i2c
            identity = bus.readfrom_mem(0x77, 0xD0, 1)[0]
            print("BMP180 ID", hex(identity))
            assert identity == 0x55, "unexpected sensor identity; no conversion started"
            calibration = struct.unpack(">hhhHHHhhhhh", bus.readfrom_mem(0x77, 0xAA, 22))
            bus.writeto_mem(0x77, 0xF4, b"\x2e")
            time.sleep_ms(5)
            assert not bus.readfrom_mem(0x77, 0xF4, 1)[0] & 0x20, "temperature conversion not complete"
            raw_temperature = struct.unpack(">H", bus.readfrom_mem(0x77, 0xF6, 2))[0]
            bus.writeto_mem(0x77, 0xF4, b"\x34")
            time.sleep_ms(5)
            assert not bus.readfrom_mem(0x77, 0xF4, 1)[0] & 0x20, "pressure conversion not complete"
            raw_pressure = int.from_bytes(bus.readfrom_mem(0x77, 0xF6, 3), "big") >> 8
            temperature, pressure = _compensate(calibration, raw_temperature, raw_pressure)
            print("BMP180 raw temperature/pressure", raw_temperature, raw_pressure)
            print("BMP180 temperature C / pressure Pa", temperature, pressure)
            assert -40 <= temperature <= 85 and 30000 <= pressure <= 110000
        finally:
            grove.close()
            assert power.get_power_config() == original_power
            assert not power.is_grove_power_enabled()
            print("Grove closed; original PMIC config", hex(original_power), "BOOST off")
        internal = papercolor.i2c()
        temperature, humidity = SHT4X(internal).measure()
        assert -45 <= temperature <= 130 and 0 <= humidity <= 100
        when = RX8130(internal).datetime()
        assert 0 <= when[4] < 24 and 0 <= when[5] < 60
        print("internal SHT40 temperature/humidity", temperature, humidity)
        print("internal RTC", when)


unittest.main()
