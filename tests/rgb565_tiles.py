# SPDX-License-Identifier: MIT

"""Device-native tile conversion tests; no LVGL or powered panel required."""

import unittest

import framebuf

import ed2208_native as native


class RGB565Tests(unittest.TestCase):
    def test_colors_clipping_and_source_ownership(self):
        source = bytearray(b"\x00\x00\xff\xff\xe0\xff\x00\xf8\x1f\x00\xe0\x07")
        for width, height in ((400, 600), (600, 400)):
            packed = bytearray(b"\x11" * 120000)
            fb = framebuf.FrameBuffer(packed, width, height, framebuf.GS4_HMSB)
            native.blit_rgb565(packed, width, 1, 1, 3, 2, source)
            assert [fb.pixel(x, 1) for x in range(5)] == [1, 0, 1, 2, 1]
            assert [fb.pixel(x, 2) for x in range(5)] == [1, 3, 5, 6, 1]
            native.blit_rgb565(packed, width, -1, -1, 3, 2, source)
            assert fb.pixel(0, 0) == 5 and fb.pixel(1, 0) == 6
            native.blit_rgb565(packed, width, width - 1, height - 1, 3, 2, source)
            assert fb.pixel(width - 1, height - 1) == 0
            frozen = bytes(packed)
            for arguments in (
                (packed, width, 0, 0, 3, 2, source[:-1]),
                (packed, width, 0, 0, 400, 150, packed),
            ):
                with self.assertRaises(ValueError):
                    native.blit_rgb565(*arguments)
                assert packed == frozen
            source[:] = b"\x00" * len(source)
            assert packed == frozen
            source[:] = b"\x00\x00\xff\xff\xe0\xff\x00\xf8\x1f\x00\xe0\x07"
        print("native tile colors, clipping, nibble neighbors, byte order and alias rejection passed")


if __name__ == "__main__":
    unittest.main()
