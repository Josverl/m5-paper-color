"""Safe PaperColor Grove I2C access with opt-in 5 V supply."""


def _new_grove_i2c():
    from machine import I2C

    return I2C(1)


class Grove:
    """Expose the separate Grove bus without implying 5 V-tolerant logic."""

    def __init__(self, power, i2c=None, i2c_factory=_new_grove_i2c):
        self._power = power
        self._i2c = i2c
        self._i2c_factory = i2c_factory
        self._owns_i2c = False
        self._original_power = None
        self._fixture = None
        self._active = False

    @property
    def i2c(self):
        self._ensure_open()
        return self._i2c

    @property
    def fixture(self):
        return self._fixture

    def open(self, power_on=False, fixture=None):
        if self._active:
            if power_on:
                self.set_power(True, fixture)
            return self
        if power_on:
            self._check_fixture(fixture)

        if self._i2c is None:
            try:
                self._i2c = self._i2c_factory()
            except Exception as error:
                raise RuntimeError("Grove I2C creation failed: %s" % error) from error
            if self._i2c is None:
                raise RuntimeError("Grove I2C factory returned no bus")
            self._owns_i2c = True

        original_power = self._power.is_grove_power_enabled()
        try:
            if power_on and not original_power:
                self._power.set_grove_power(True)
        except Exception:
            self._release_owned_i2c()
            raise

        self._original_power = original_power
        self._fixture = fixture if power_on else None
        self._active = True
        return self

    def set_power(self, enabled, fixture=None):
        self._ensure_open()
        if enabled:
            self._check_fixture(fixture)
            self._fixture = fixture
        self._power.set_grove_power(enabled)
        if not enabled:
            self._fixture = None
        return self

    def close(self):
        if not self._active:
            return
        power_error = None
        try:
            if self._power.is_grove_power_enabled() != self._original_power:
                self._power.set_grove_power(self._original_power)
        except Exception as error:
            power_error = error

        try:
            if self._owns_i2c:
                self._release_owned_i2c()
        except Exception as i2c_error:
            if power_error is not None:
                raise RuntimeError(
                    "Grove power restoration failed: %s; I2C cleanup failed: %s"
                    % (power_error, i2c_error)
                ) from power_error
            raise
        finally:
            self._active = False
            self._original_power = None
            self._fixture = None

        if power_error is not None:
            raise power_error

    @staticmethod
    def _check_fixture(fixture):
        if not isinstance(fixture, str) or not fixture.strip():
            raise ValueError("enabling Grove power requires a known fixture identifier")

    def _release_owned_i2c(self):
        try:
            release = getattr(self._i2c, "deinit", None)
            if release is None:
                release = getattr(self._i2c, "close", None)
            if release is None:
                raise RuntimeError("owned Grove I2C has no deinit or close method")
            release()
        finally:
            self._i2c = None
            self._owns_i2c = False

    def _ensure_open(self):
        if not self._active:
            raise RuntimeError("Grove bus is not open")
