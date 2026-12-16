# SPDX-License-Identifier: MIT

"""CWriter font interface reusing MicroPython's built-in 8x8 font."""

import framebuf


def height():
    return 8


def max_width():
    return 8


def hmap():
    return True


def reverse():
    return False


def get_ch(char):
    glyph = bytearray(8)
    framebuf.FrameBuffer(glyph, 8, 8, framebuf.MONO_HLSB).text(char, 0, 0, 1)
    return glyph, 8, 8
