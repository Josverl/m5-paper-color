# SPDX-License-Identifier: MIT

"""PaperColor microSD lifecycle for the shared native SPI transport."""


def _new_cs():
    from machine import Pin
    from papercolor import SD_CS

    return Pin(SD_CS, Pin.OUT, value=1)


class PaperColorSD:
    """Mountable SD block device with reversible PMIC detection/power."""

    def __init__(
        self,
        power,
        spi,
        cs_factory=_new_cs,
        card_factory=None,
    ):
        self._power = power
        self._spi = spi
        self._cs_factory = cs_factory
        self._card_factory = card_factory
        self._cs = None
        self._card = None
        self._detect_state = None
        self._original_sd_power = None
        self._active = False
        self._mounted = None

    @property
    def card(self):
        self._ensure_open()
        return self._card

    def card_present(self):
        state = self._power.prepare_sd_detect()
        try:
            return self._power.is_sd_present()
        finally:
            self._power.restore_sd_detect(state)

    def open(self, baudrate=1320000):
        if self._active:
            return self
        detect_state = self._power.prepare_sd_detect()
        original_power = self._power.is_sd_power_enabled()
        try:
            if not self._power.is_sd_present():
                raise OSError("no SD card")
            if not original_power:
                self._power.set_sd_power(True)
            self._cs = self._cs_factory()
            factory = self._card_factory
            if factory is None:
                from sdcard import SDCard

                factory = SDCard
            self._card = factory(self._spi, self._cs, baudrate)
        except Exception:
            self._cleanup_spi()
            if self._power.is_sd_power_enabled() != original_power:
                self._power.set_sd_power(original_power)
            self._power.restore_sd_detect(detect_state)
            self._clear_state()
            raise

        self._detect_state = detect_state
        self._original_sd_power = original_power
        self._active = True
        return self

    def mount(self, path="/sd"):
        self._ensure_open()
        if self._mounted is not None:
            raise RuntimeError("SD card is already mounted")
        import os

        os.mount(self._card, path)
        self._mounted = path
        return path

    def unmount(self):
        self._ensure_open()
        if self._mounted is None:
            return
        import os

        os.umount(self._mounted)
        self._mounted = None

    def close(self):
        if not self._active:
            return
        first_error = None
        try:
            self.unmount()
        except Exception as error:
            first_error = error
        try:
            if self._cs is not None:
                self._cs(1)
        except Exception as error:
            if first_error is None:
                first_error = error
        try:
            self._cleanup_spi()
        except Exception as error:
            if first_error is None:
                first_error = error
        try:
            if self._power.is_sd_power_enabled() != self._original_sd_power:
                self._power.set_sd_power(self._original_sd_power)
        except Exception as error:
            if first_error is None:
                first_error = error
        try:
            self._power.restore_sd_detect(self._detect_state)
        except Exception as error:
            if first_error is None:
                first_error = error
        self._clear_state()
        if first_error is not None:
            raise first_error

    def _cleanup_spi(self):
        deinit = getattr(self._spi, "deinit", None)
        if deinit is not None:
            deinit()

    def _clear_state(self):
        self._cs = None
        self._card = None
        self._detect_state = None
        self._original_sd_power = None
        self._active = False
        self._mounted = None

    def _ensure_open(self):
        if not self._active:
            raise RuntimeError("SD card is not open")
