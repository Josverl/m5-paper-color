# SPDX-License-Identifier: MIT

"""Packed native drawing surface with explicit, coalesced display commits."""

import time

import framebuf
from micropython import const
from papercolor_display import Display

BLACK = const(0)
WHITE = const(1)
YELLOW = const(2)
RED = const(3)
BLUE = const(5)
GREEN = const(6)


class Canvas(framebuf.FrameBuffer):
    """Draw freely; show commits an immutable image, wait drains the latest pending."""

    def __init__(self, rotation=0, display=None):
        if not 0 <= rotation <= 3:
            raise ValueError("rotation must be 0..3")
        self.width, self.height = (600, 400) if rotation & 1 else (400, 600)
        self.stride = self.width
        self.format = framebuf.GS4_HMSB
        self.rotation = rotation
        self.buffer = bytearray(120000)
        super().__init__(self.buffer, self.width, self.height, self.format, self.stride)
        self.fill(WHITE)
        self._shown = b""
        self._pending = None
        self._display = Display() if display is None else display

    def show(self):
        """Start a changed image now, or replace the one pending during BUSY."""
        self._display._ensure_open()
        if self.buffer == self._shown:
            self._pending = None
            return False
        snapshot = self._pending if self.buffer == self._pending else bytes(self.buffer)
        if self._display.busy():
            self._pending = snapshot
            return False
        self._start(snapshot)
        return True

    commit = show

    def busy(self):
        """Report physical BUSY; use wait to also drain a pending commit."""
        return self._display.busy()

    async def wait(self, timeout_ms=45000):
        """Drain active/latest pending work under one deadline; cancellation retains it."""
        self._display._ensure_open()
        started = time.ticks_ms()
        while True:
            remaining = timeout_ms - time.ticks_diff(time.ticks_ms(), started)
            await self._display.wait(max(0, remaining))
            if self._pending is None:
                return
            if time.ticks_diff(time.ticks_ms(), started) >= timeout_ms:
                raise OSError(116, "pending display deadline expired; rail left enabled")
            self._start(self._pending)

    def close(self):
        """Close only an idle panel, intentionally discarding any unstarted commit."""
        self._display.close()
        self._pending = None

    def _start(self, snapshot):
        self._display.upload(snapshot, self.rotation)
        self._display.refresh_start()
        self._shown = snapshot
        self._pending = None
