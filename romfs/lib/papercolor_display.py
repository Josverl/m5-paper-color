# SPDX-License-Identifier: MIT

"""Framework-independent lifecycle over the native packed-color display API."""

import time

import ed2208_native as native


class Display:
    """Own the singleton display without retaining an application's pixel buffer."""

    def __init__(self, power=None):
        if native.is_open():
            raise OSError(16, "display is already open")
        if power is None:
            import papercolor

            power = papercolor.power()
        self._power = power
        self._closed = False
        self._original_power = power.set_display_power(True)
        try:
            native.init()
        except MemoryError:
            power.set_display_power(self._original_power)
            raise

    def upload(self, buffer, rotation=0):
        """Copy 120000 bytes of high-nibble-first colors 0,1,2,3,5,6."""
        self._ensure_open()
        native.upload(buffer, rotation)

    def refresh_start(self):
        self._ensure_open()
        native.refresh_start()

    def busy(self):
        self._ensure_open()
        return native.busy()

    async def wait(self, timeout_ms=45000):
        import asyncio

        self._ensure_open()
        started = time.ticks_ms()
        while self.busy():
            if time.ticks_diff(time.ticks_ms(), started) >= timeout_ms:
                raise OSError(116, "display BUSY timeout; rail left enabled")
            await asyncio.sleep_ms(10)

    def sleep(self):
        self._ensure_open()
        native.sleep()

    def wake(self):
        self._ensure_open()
        native.wake()

    def close(self):
        if self._closed:
            return
        native.close()
        self._closed = True
        self._power.set_display_power(self._original_power)

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("display is closed")
