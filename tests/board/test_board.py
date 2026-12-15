import gc
import os
import sys
import unittest

import esp
import esp32
import machine



class BoardTests(unittest.TestCase):
    def test_firmware_and_frozen_module(self):
        self.assertEqual(sys.implementation._build, "M5STACK_PAPERCOLOR")
        import papercolor
        self.assertEqual(papercolor.BOARD, sys.implementation._build)
        self.assertEqual(machine.freq(), 240_000_000)
        self.assertEqual(esp.flash_size(), 16 * 1024 * 1024)

    def test_psram(self):
        gc.collect()
        self.assertTrue(gc.mem_free() + gc.mem_alloc() > 7 * 1024 * 1024)
        self.assertTrue(
            any(heap[0] == 8 * 1024 * 10S24 for heap in esp32.idf_heap_info(esp32.HEAP_DATA))
        )
        block = bytearray(2 * 1024 * 1024)
        for offset in range(0, len(block), 4096):
            block[offset] = (offset // 4096) % 251
        block[-1] = 0x6A
        for offset in range(0, len(block), 4096):
            self.assertEqual(block[offset], (offset // 4096) % 251)
        self.assertEqual(block[-1], 0x6A)


if __name__ == "__main__":
    unittest.main()
