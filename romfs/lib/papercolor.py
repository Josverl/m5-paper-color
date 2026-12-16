"""PaperColor C151 constants and lazy shared board resources."""

from micropython import const

BOARD = "M5STACK_PAPERCOLOR"

I2C_SCL = const(2)
I2C_SDA = const(3)
GROVE_SCL = const(5)
GROVE_SDA = const(4)

M5PM1_ADDR = const(0x6E)
SHT40_ADDR = const(0x44)
RTC_ADDR = const(0x32)
ES8311_ADDR = const(0x18)
ES7210_ADDR = const(0x40)

SPI_SCK = const(15)
SPI_MOSI = const(13)
SPI_MISO = const(14)
EPD_CS = const(44)
EPD_DC = const(43)
EPD_RST = const(12)
EPD_BUSY = const(11)
SD_CS = const(47)

BUTTON_DOWN = BUTTON_A = const(10)
BUTTON_UP = BUTTON_B = const(9)
BUTTON_TOP = BUTTON_C = const(1)
RGB = const(21)
IR_TX = const(48)
RTC_IRQ = const(7)

AUDIO_MCLK = const(42)
AUDIO_WS = const(41)
AUDIO_BCLK = const(40)
AUDIO_DIN = const(39)
AUDIO_DOUT = const(38)
AUDIO_POWER = const(45)
SPEAKER_ENABLE = const(46)

PMIC_EPD_ENABLE = const(0)
PMIC_SD_DETECT = const(1)
PMIC_RTC_IRQ = const(2)
PMIC_SD_ENABLE = const(3)
PMIC_SD_DETECT_ENABLE = const(4)


def _new_internal_i2c():
    from machine import I2C

    return I2C(0, freq=100_000)


def _new_shared_spi():
    from ed2208_native import sd_spi

    return sd_spi()


def _new_power(i2c):
    from m5pm1 import M5PM1

    return M5PM1(i2c)


class Board:
    """Own lazily created buses while leaving injected resources untouched."""

    def __init__(
        self,
        i2c=None,
        spi=None,
        power=None,
        i2c_factory=_new_internal_i2c,
        spi_factory=_new_shared_spi,
        power_factory=_new_power,
    ):
        self._i2c = i2c
        self._spi = spi
        self._power = power
        self._i2c_factory = i2c_factory
        self._spi_factory = spi_factory
        self._power_factory = power_factory
        self._owns_i2c = False
        self._owns_spi = False
        self._owns_power = False

    def i2c(self):
        if self._i2c is None:
            self._i2c = self._create("I2C", self._i2c_factory)
            self._owns_i2c = True
        return self._i2c

    def spi(self):
        if self._spi is None:
            self._spi = self._create("SPI", self._spi_factory)
            self._owns_spi = True
        return self._spi

    def power(self):
        if self._power is None:
            if self._power_factory is None:
                raise RuntimeError("PaperColor power controller is not configured")
            had_i2c = self._i2c is not None
            try:
                self._power = self._create_power()
            except Exception as error:
                if not had_i2c and self._owns_i2c:
                    self._release_created_i2c_after_power_failure(error)
                raise
            self._owns_power = True
        return self._power

    def close(self):
        first_error = None
        failures = []
        resources = (
            ("power", self._power, self._owns_power),
            ("SPI", self._spi, self._owns_spi),
            ("I2C", self._i2c, self._owns_i2c),
        )

        for name, resource, owned in resources:
            if not owned:
                continue
            try:
                self._release(resource)
            except Exception as error:
                if first_error is None:
                    first_error = error
                failures.append("%s: %s" % (name, error))
            finally:
                self._clear_owned(name)

        if failures:
            raise RuntimeError(
                "PaperColor resource cleanup failed: %s" % "; ".join(failures)
            ) from first_error

    @staticmethod
    def _create(name, factory):
        if factory is None:
            raise RuntimeError("PaperColor %s factory is not configured" % name)
        try:
            resource = factory()
        except Exception as error:
            raise RuntimeError(
                "PaperColor %s creation failed: %s" % (name, error)
            ) from error
        if resource is None:
            raise RuntimeError("PaperColor %s factory returned no resource" % name)
        return resource

    def _create_power(self):
        try:
            resource = self._power_factory(self.i2c())
        except Exception as error:
            raise RuntimeError(
                "PaperColor power controller creation failed: %s" % error
            ) from error
        if resource is None:
            raise RuntimeError("PaperColor power controller factory returned no resource")
        return resource

    @staticmethod
    def _release(resource):
        release = getattr(resource, "deinit", None)
        if release is None:
            release = getattr(resource, "close", None)
        if release is None:
            raise RuntimeError("resource has no deinit or close method")
        release()

    def _release_created_i2c_after_power_failure(self, creation_error):
        try:
            self._release(self._i2c)
        except Exception as error:
            raise RuntimeError(
                "PaperColor power controller creation failed: %s; I2C cleanup failed: %s"
                % (creation_error, error)
            ) from creation_error
        finally:
            self._clear_owned("I2C")

    def _clear_owned(self, name):
        if name == "power":
            self._power = None
            self._owns_power = False
        elif name == "SPI":
            self._spi = None
            self._owns_spi = False
        elif name == "I2C":
            self._i2c = None
            self._owns_i2c = False


board = Board()


def i2c():
    return board.i2c()


def spi():
    return board.spi()


def power():
    return board.power()


def close():
    board.close()
