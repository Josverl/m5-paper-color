import time
import unittest

from machine import I2C
import papercolor


def crc8(data):
    crc = 0xFF
    for value in data:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


class InternalI2CTests(unittest.TestCase):
    def setUp(self):
        self.i2c = I2C(0, freq=100_000)

    def test_sht40_measurement(self):
        self.i2c.writeto(papercolor.SHT40_ADDR, b"\xfd")
        time.sleep_ms(10)
        data = self.i2c.readfrom(papercolor.SHT40_ADDR, 6)
        for offset in (0, 3):
            self.assertEqual(crc8(data[offset : offset + 2]), data[offset + 2])
        temperature = -45 + 175 * ((data[0] << 8) | data[1]) / 65535
        humidity = -6 + 125 * ((data[3] << 8) | data[4]) / 65535
        self.assertTrue(-40 <= temperature <= 125)
        print("SHT40 temperature C / raw relative humidity %:", temperature, humidity)

    def test_rx8130_clock_progress(self):
        flags = self.i2c.readfrom_mem(papercolor.RTC_ADDR, 0x1D, 2)
        if flags[0] & 0x02:
            self.skipTest("RX8130 voltage-loss flag set; clock validity needs explicit setup")
        if flags[1] & 0x40:
            self.skipTest("RX8130 STOP bit set; test does not change clock configuration")
        seconds = []
        for _ in range(2):
            raw = self.i2c.readfrom_mem(papercolor.RTC_ADDR, 0x10, 1)[0] & 0x7F
            self.assertLessEqual(raw & 0x0F, 9)
            self.assertLessEqual(raw >> 4, 5)
            seconds.append((raw >> 4) * 10 + (raw & 0x0F))
            if len(seconds) == 1:
                time.sleep_ms(1200)
        self.assertTrue(1 <= (seconds[1] - seconds[0]) % 60 <= 3)


if __name__ == "__main__":
    unittest.main()
