"""Explicit power and lifecycle for the two PaperColor RGB LEDs."""

from micropython import const


COUNT = const(2)
DEFAULT_MAX_COMPONENT = const(32)


def _new_pixels():
    from machine import Pin
    from neopixel import NeoPixel
    from papercolor import RGB

    return NeoPixel(Pin(RGB, Pin.OUT), COUNT)


class RGBLEDs:
    """Drive two onboard LEDs at bounded brightness with reversible power."""

    def __init__(self, power, pixel_factory=_new_pixels, max_component=DEFAULT_MAX_COMPONENT):
        if not 0 <= max_component <= 255:
            raise ValueError("max_component must be 0..255")
        self._power = power
        self._pixel_factory = pixel_factory
        self._max_component = max_component
        self._pixels = None
        self._original_power = None
        self._active = False

    def open(self):
        if self._active:
            return self
        original_power = self._power.is_rgb_power_enabled()
        try:
            if not original_power:
                self._power.set_rgb_power(True)
            pixels = self._pixel_factory()
            pixels.fill((0, 0, 0))
            pixels.write()
        except Exception:
            if not original_power:
                self._power.set_rgb_power(original_power)
            raise

        self._pixels = pixels
        self._original_power = original_power
        self._active = True
        return self

    def set(self, colors):
        self._ensure_open()
        if len(colors) != COUNT:
            raise ValueError("colors must contain two RGB values")
        for index, color in enumerate(colors):
            if len(color) != 3:
                raise ValueError("each color must contain red, green, blue")
            red, green, blue = color
            for component in color:
                if not 0 <= component <= self._max_component:
                    raise ValueError(
                        "RGB components must be 0..%d" % self._max_component
                    )
            self._pixels[index] = (red, green, blue)
        self._pixels.write()

    def clear(self):
        self._ensure_open()
        self._pixels.fill((0, 0, 0))
        self._pixels.write()

    def close(self):
        if not self._active:
            return
        clear_error = None
        try:
            self.clear()
        except Exception as error:
            clear_error = error

        try:
            if not self._original_power:
                self._power.set_rgb_power(self._original_power)
        except Exception as restore_error:
            if clear_error is not None:
                raise RuntimeError(
                    "RGB clear failed: %s; power restoration failed: %s"
                    % (clear_error, restore_error)
                ) from clear_error
            raise
        finally:
            self._active = False
            self._pixels = None
            self._original_power = None

        if clear_error is not None:
            raise clear_error

    def _ensure_open(self):
        if not self._active:
            raise RuntimeError("RGB LEDs are not open")

