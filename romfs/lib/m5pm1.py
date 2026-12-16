# SPDX-FileCopyrightText: 2023 M5Stack
# SPDX-License-Identifier: MIT

"""Minimal M5PM1 status and peripheral-rail control for PaperColor."""

from micropython import const

DEFAULT_ADDR = const(0x6E)

REG_DEVICE_ID = const(0x00)
REG_PWR_SRC = const(0x04)
REG_PWR_CFG = const(0x06)
REG_GPIO_MODE = const(0x10)
REG_GPIO_OUT = const(0x11)
REG_GPIO_IN = const(0x12)
REG_GPIO_DRV = const(0x13)
REG_GPIO_PULL = const(0x14)
REG_GPIO_FUNCTION = const(0x16)
REG_GPIO_WAKE = const(0x18)
REG_GPIO_WAKE_EDGE = const(0x19)

PWR_CHARGE = const(1 << 0)
PWR_DCDC = const(1 << 1)
PWR_LDO = const(1 << 2)
PWR_BOOST = const(1 << 3)

GPIO_DISPLAY = const(0)
GPIO_SD_DETECT = const(1)
GPIO_SD_POWER = const(3)
GPIO_SD_DETECT_POWER = const(4)


class M5PM1:
    """Read M5PM1 state and control explicit PaperColor peripheral supplies."""

    def __init__(self, i2c, addr=DEFAULT_ADDR):
        addr = int(addr)
        if not 0 <= addr <= 0x7F:
            raise ValueError("addr must be 0..127")
        if not hasattr(i2c, "readfrom_mem") or not hasattr(i2c, "writeto_mem"):
            raise TypeError("i2c must provide readfrom_mem and writeto_mem")

        from time import sleep_ms, sleep_us

        self.i2c = i2c
        self.addr = addr
        self._sleep_ms = sleep_ms
        self._sleep_us = sleep_us
        self._closed = False
        self.wake()

    def wake(self):
        """Wake an idle controller, ignoring only its documented first NACK."""
        self._ensure_open()
        if hasattr(self.i2c, "writeto"):
            try:
                self.i2c.writeto(self.addr, b"")
            except OSError:
                pass
        self._sleep_ms(10)

    def close(self):
        self._closed = True

    def get_device_info(self):
        return tuple(self._read(0x00, 4))

    def get_power_source(self):
        return self._read(REG_PWR_SRC, 1)[0] & 0x07

    def get_power_config(self):
        return self._read(REG_PWR_CFG, 1)[0]

    def is_charging_enabled(self):
        return bool(self.get_power_config() & PWR_CHARGE)

    def is_dcdc_enabled(self):
        return bool(self.get_power_config() & PWR_DCDC)

    def is_rgb_power_enabled(self):
        return bool(self.get_power_config() & PWR_LDO)

    def is_grove_power_enabled(self):
        return bool(self.get_power_config() & PWR_BOOST)

    def set_rgb_power(self, enabled):
        return self._set_power_bit(PWR_LDO, enabled)

    def set_grove_power(self, enabled):
        return self._set_power_bit(PWR_BOOST, enabled)

    def is_display_power_enabled(self):
        return self._is_gpio_output_high(GPIO_DISPLAY)

    def set_display_power(self, enabled):
        return self._set_gpio_output(GPIO_DISPLAY, enabled)

    def is_sd_power_enabled(self):
        return self._is_gpio_output_high(GPIO_SD_POWER)

    def set_sd_power(self, enabled):
        return self._set_gpio_output(GPIO_SD_POWER, enabled)

    def is_sd_detect_enabled(self):
        return self._is_gpio_output_high(GPIO_SD_DETECT_POWER)

    def set_sd_detect_power(self, enabled):
        return self._set_gpio_output(GPIO_SD_DETECT_POWER, enabled)

    def prepare_sd_detect(self):
        mode = self._read(REG_GPIO_MODE, 1)[0]
        pull = self._read(REG_GPIO_PULL, 1)[0]
        output = self._read(REG_GPIO_OUT, 1)[0]
        previous = (
            bool(mode & (1 << GPIO_SD_DETECT)),
            (pull >> (GPIO_SD_DETECT * 2)) & 0x03,
            bool(output & (1 << GPIO_SD_DETECT_POWER)),
            bool(mode & (1 << GPIO_SD_DETECT_POWER)),
        )

        self._update_byte(
            REG_GPIO_MODE,
            1 << GPIO_SD_DETECT,
            0,
        )
        self._update_byte(
            REG_GPIO_PULL,
            0x03 << (GPIO_SD_DETECT * 2),
            0x01 << (GPIO_SD_DETECT * 2),
        )
        self.set_sd_detect_power(True)
        return previous

    def restore_sd_detect(self, state):
        detect_mode, pull, output, output_mode = state
        self.set_sd_detect_power(output)
        self._update_byte(
            REG_GPIO_MODE,
            1 << GPIO_SD_DETECT_POWER,
            (1 << GPIO_SD_DETECT_POWER) if output_mode else 0,
        )
        self._update_byte(
            REG_GPIO_PULL,
            0x03 << (GPIO_SD_DETECT * 2),
            pull << (GPIO_SD_DETECT * 2),
        )
        self._update_byte(
            REG_GPIO_MODE,
            1 << GPIO_SD_DETECT,
            (1 << GPIO_SD_DETECT) if detect_mode else 0,
        )

    def is_sd_present(self):
        return not bool(self._read(REG_GPIO_IN, 1)[0] & (1 << GPIO_SD_DETECT))

    def prepare_rtc_wake(self):
        """Route RX8130's active-low IRQ through PYG2, without removing ESP power."""
        state = bytes(self._read(reg, 1)[0] for reg in (REG_GPIO_MODE, REG_GPIO_PULL, REG_GPIO_FUNCTION, REG_GPIO_WAKE, REG_GPIO_WAKE_EDGE))
        if state[3] & 1:
            raise RuntimeError("PYG0 wake conflicts with PYG2 RTC wake")
        try:
            self._update_byte(REG_GPIO_MODE, 0x04, 0)
            self._update_byte(REG_GPIO_PULL, 0x30, 0x10)
            self._update_byte(REG_GPIO_FUNCTION, 0x30, 0x20)
            self._update_byte(REG_GPIO_WAKE_EDGE, 0x04, 0)
            self._update_byte(REG_GPIO_WAKE, 0x04, 0x04)
        except BaseException as error:
            try:
                self.restore_rtc_wake(state)
            except (OSError, RuntimeError) as restore_error:
                raise RuntimeError(f"RTC wake setup failed: {error}; restoration failed: {restore_error}") from error
            raise
        return state

    def restore_rtc_wake(self, state):
        assert len(state) == 5
        self._update_byte(REG_GPIO_WAKE, 0x04, 0)
        self._update_byte(REG_GPIO_FUNCTION, 0x30, state[2] & 0x30)
        self._update_byte(REG_GPIO_PULL, 0x30, state[1] & 0x30)
        self._update_byte(REG_GPIO_MODE, 0x04, state[0] & 0x04)
        self._update_byte(REG_GPIO_WAKE_EDGE, 0x04, state[4] & 0x04)
        self._update_byte(REG_GPIO_WAKE, 0x04, state[3] & 0x04)

    def _set_power_bit(self, mask, enabled):
        enabled = self._check_bool(enabled)
        current = self._read(REG_PWR_CFG, 1)[0]
        previous = bool(current & mask)
        updated = (current | mask) if enabled else (current & ~mask)
        if updated != current:
            self._write(REG_PWR_CFG, bytes((updated,)))
        return previous

    def _is_gpio_output_high(self, gpio):
        return bool(self._read(REG_GPIO_OUT, 1)[0] & (1 << gpio))

    def _update_byte(self, reg, mask, value):
        current = self._read(reg, 1)[0]
        updated = (current & ~mask) | (value & mask)
        if updated != current:
            self._write(reg, bytes((updated,)))

    def _set_gpio_output(self, gpio, enabled):
        enabled = self._check_bool(enabled)
        bit = 1 << gpio
        if enabled and gpio == GPIO_DISPLAY:
            self._update_byte(REG_GPIO_DRV, bit, 0)
        output = self._read(REG_GPIO_OUT, 1)[0]
        previous = bool(output & bit)
        updated_output = (output | bit) if enabled else (output & ~bit)

        if not enabled and updated_output != output:
            self._write(REG_GPIO_OUT, bytes((updated_output,)))
            output = updated_output

        mode = self._read(REG_GPIO_MODE, 1)[0]
        updated_mode = mode | bit
        if updated_mode != mode:
            self._write(REG_GPIO_MODE, bytes((updated_mode,)))

        if enabled and updated_output != output:
            self._write(REG_GPIO_OUT, bytes((updated_output,)))
        return previous

    def _read(self, reg, length):
        self._ensure_open()
        try:
            data = self.i2c.readfrom_mem(self.addr, reg, length)
        except OSError as error:
            raise OSError("m5pm1 read failed at 0x%02x register 0x%02x: %s" % (self.addr, reg, error)) from error
        self._sleep_us(500)
        return data

    def _write(self, reg, data):
        self._ensure_open()
        try:
            self.i2c.writeto_mem(self.addr, reg, data)
        except OSError as error:
            raise OSError("m5pm1 write failed at 0x%02x register 0x%02x: %s" % (self.addr, reg, error)) from error
        self._sleep_us(500)

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("m5pm1 controller is closed")

    @staticmethod
    def _check_bool(value):
        if value in (False, True, 0, 1):
            return bool(value)
        raise ValueError("enabled must be bool, 0, or 1")
