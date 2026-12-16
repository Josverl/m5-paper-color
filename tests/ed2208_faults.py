# SPDX-License-Identifier: MIT

"""Software fault injection; requires addresses from the exact flashed ELF."""

import asyncio
import sys
import unittest

import machine
import papercolor
from papercolor_display import Display

import ed2208_native as native

ADDRESSES = sys.modules.get("_ed2208_fault_addresses")
if ADDRESSES is None:
    print("SKIP")
    raise SystemExit


class NativeFaultTests(unittest.TestCase):
    def setUp(self):
        self.error_address, self.started_address = ADDRESSES
        self.assertEqual(machine.mem32[self.error_address], 0)
        self.power = papercolor.power()
        self.display = Display(self.power)

    def tearDown(self):
        if native.is_open() and not native.busy():
            self.display.close()

    def test_transfer_error_preserves_power_and_allows_close_retry(self):
        machine.mem32[self.error_address] = 0x103  # ESP_ERR_INVALID_STATE
        with self.assertRaises(OSError):
            self.display.sleep()
        self.assertTrue(self.power.is_display_power_enabled())
        self.assertTrue(native.is_open())
        self.display.close()
        self.assertEqual(machine.mem32[self.error_address], 0)
        replacement = Display(self.power)
        replacement.close()

    def test_transport_timeout_is_not_silently_ignored(self):
        machine.mem32[self.error_address] = 0x107  # ESP_ERR_TIMEOUT
        with self.assertRaises(OSError) as caught:
            self.display.wake()
        self.assertEqual(caught.exception.args[0], 116)
        self.assertTrue(self.power.is_display_power_enabled())
        self.assertTrue(native.is_open())

    def test_native_refresh_timeout_does_not_close_or_cut_power(self):
        frame = bytearray(120000)
        for band, value in enumerate((0x00, 0x11, 0x22, 0x33, 0x55, 0x66)):
            frame[band * 20000 : (band + 1) * 20000] = bytes((value,)) * 20000
        self.display.upload(frame)
        self.display.refresh_start()
        self.assertTrue(self.display.busy())
        address = self.started_address
        saved = machine.mem32[address], machine.mem32[address + 4]
        try:
            # Expire the native deadline without altering the physical BUSY input.
            machine.mem32[address] = (-40000000) & 0xFFFFFFFF
            machine.mem32[address + 4] = 0xFFFFFFFF
            with self.assertRaises(OSError) as caught:
                self.display.busy()
            self.assertEqual(caught.exception.args[0], 116)
            self.assertTrue(self.power.is_display_power_enabled())
            with self.assertRaises(OSError) as caught:
                self.display.close()
            self.assertEqual(caught.exception.args[0], 16)
        finally:
            machine.mem32[address], machine.mem32[address + 4] = saved
        asyncio.run(self.display.wait())


if __name__ == "__main__":
    unittest.main()
