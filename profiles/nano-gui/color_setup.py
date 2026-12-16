# SPDX-License-Identifier: MIT

"""Optional nano-gui setup; importing this module never opens the display."""

import framebuf
from drivers.boolpalette import BoolPalette
from papercolor_framebuf import Canvas

_COLORS = ((0, 0, 0, 0), (1, 255, 255, 255), (2, 255, 255, 0), (3, 255, 0, 0), (5, 0, 0, 255), (6, 0, 255, 0))


class SSD(Canvas):
    def __init__(self, rotation=0, display=None):
        from gui.core.nanogui import DObject

        self.palette = BoolPalette(framebuf.GS4_HMSB)
        super().__init__(rotation, display)
        # Register without nano-gui's first-refresh blank waveform.
        DObject.devices[self] = set()

    @staticmethod
    def rgb(red, green, blue):
        best, distance = 0, 196608
        for color, r, g, b in _COLORS:
            candidate = (red - r) ** 2 + (green - g) ** 2 + (blue - b) ** 2
            if candidate < distance:
                best, distance = color, candidate
        return best

    def close(self):
        from gui.core.nanogui import DObject
        from gui.core.writer import Writer

        super().close()
        DObject.devices.pop(self, None)
        Writer.state.pop(id(self), None)
