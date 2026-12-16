# SPDX-FileCopyrightText: Copyright (c) 2026 easytarget
# SPDX-FileCopyrightText: Copyright (c) 2026 Owen Carter
# SPDX-FileCopyrightText: Copyright (c) M5Stack Technology CO LTD
# SPDX-License-Identifier: BSD-3-Clause AND MIT

"""Side-effect-free RX8130 time and alarm access."""

from micropython import const

DEFAULT_ADDR = const(0x32)

REG_TIME = const(0x10)
REG_ALARM = const(0x17)
REG_EXTENSION = const(0x1C)
REG_FLAG = const(0x1D)
REG_CONTROL0 = const(0x1E)
REG_CENTURY = const(0x20)

FLAG_ALARM = const(1 << 3)
FLAG_VOLTAGE_LOSS = const(1 << 1)
CONTROL_STOP = const(1 << 6)
CONTROL_ALARM_IRQ = const(1 << 3)
EXTENSION_DATE_ALARM = const(1 << 3)

_CLEAR_ALARM = const(0xB7)
_CLEAR_VOLTAGE_LOSS = const(0xFD)
_MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


class InvalidTimeError(RuntimeError):
    pass


class RX8130:
    """Read and explicitly set time and alarm without changing backup power."""

    def __init__(self, i2c, addr=DEFAULT_ADDR):
        if not 0 <= int(addr) <= 0x7F:
            raise ValueError("addr must be 0..127")
        if not hasattr(i2c, "readfrom_mem") or not hasattr(i2c, "writeto_mem"):
            raise TypeError("i2c must provide readfrom_mem and writeto_mem")
        self.i2c = i2c
        self.addr = int(addr)

    def flags(self):
        return self._read(REG_FLAG, 1)[0]

    def is_valid(self):
        flags = self.flags()
        stopped = bool(self._read(REG_CONTROL0, 1)[0] & CONTROL_STOP)
        return not (flags & FLAG_VOLTAGE_LOSS) and not stopped

    def datetime(self):
        if not self.is_valid():
            raise InvalidTimeError("RX8130 time is invalid or stopped")
        data = self._read(REG_TIME, 7)
        century = _bcd_to_byte(self._read(REG_CENTURY, 1)[0])
        second = _bcd_to_byte(data[0] & 0x7F)
        minute = _bcd_to_byte(data[1] & 0x7F)
        hour = _bcd_to_byte(data[2] & 0x3F)
        weekday = _weekday_from_bits(data[3])
        day = _bcd_to_byte(data[4] & 0x3F)
        month = _bcd_to_byte(data[5] & 0x1F)
        year = century * 100 + _bcd_to_byte(data[6])
        _check_datetime((year, month, day, weekday, hour, minute, second, 0))
        return year, month, day, weekday, hour, minute, second, 0

    def set_datetime(self, value):
        value = tuple(value)
        if len(value) != 8:
            raise ValueError("datetime must contain 8 values")
        if not 2000 <= value[0] <= 2099:
            raise ValueError("RX8130 supports years 2000..2099")
        _check_datetime(value)
        year, month, day, weekday, hour, minute, second, _ = value
        encoded = bytes(
            (
                _byte_to_bcd(second),
                _byte_to_bcd(minute),
                _byte_to_bcd(hour),
                1 << weekday,
                _byte_to_bcd(day),
                _byte_to_bcd(month),
                _byte_to_bcd(year % 100),
            )
        )
        control = self._read(REG_CONTROL0, 1)[0]
        stopped_control = control | CONTROL_STOP
        restore_control = control

        try:
            if control != stopped_control:
                self._write(REG_CONTROL0, bytes((stopped_control,)))
            self._write(REG_TIME, encoded)
            self._write(REG_CENTURY, bytes((_byte_to_bcd(year // 100),)))
            self._write(REG_FLAG, bytes((_CLEAR_VOLTAGE_LOSS,)))
        except Exception as error:
            self._restore_after_set_time(restore_control, error)
            raise
        self._write(REG_CONTROL0, bytes((restore_control,)))

    def alarm_active(self):
        return bool(self.flags() & FLAG_ALARM)

    def alarm_state(self):
        """Snapshot configuration, refusing a pending event that cannot be restored."""
        if self.alarm_active():
            raise RuntimeError("clear or handle the pending RTC alarm first")
        return self._read(REG_ALARM, 3) + self._read(REG_EXTENSION, 1) + self._read(REG_CONTROL0, 1)

    def restore_alarm(self, state):
        """Restore owned alarm fields without changing time, timers or charging."""
        assert len(state) == 5
        self._set_alarm_irq(False)
        self._write(REG_ALARM, state[:3])
        self._update_bit(REG_EXTENSION, EXTENSION_DATE_ALARM, bool(state[3] & EXTENSION_DATE_ALARM))
        self._write(REG_FLAG, bytes((_CLEAR_ALARM,)))
        self._set_alarm_irq(bool(state[4] & CONTROL_ALARM_IRQ))

    def clear_alarm(self):
        self._set_alarm_irq(False)
        self._write(REG_ALARM, b"\x80\x80\x80")
        self._write(REG_FLAG, bytes((_CLEAR_ALARM,)))

    def set_alarm(self, minute=None, hour=None, day=None, weekday=None):
        if minute is None and hour is None and day is None and weekday is None:
            self.clear_alarm()
            return
        if day is not None and weekday is not None:
            raise ValueError("set alarm date or weekday, not both")
        if minute is not None and not 0 <= minute <= 59:
            raise ValueError("alarm minute must be 0..59")
        if hour is not None and not 0 <= hour <= 23:
            raise ValueError("alarm hour must be 0..23")
        if day is not None and not 1 <= day <= 31:
            raise ValueError("alarm day must be 1..31")
        if weekday is not None and not 0 <= weekday <= 6:
            raise ValueError("alarm weekday must be 0..6")

        self._set_alarm_irq(False)
        try:
            extension = self._read(REG_EXTENSION, 1)[0]
            if day is not None:
                extension = extension | EXTENSION_DATE_ALARM
            else:
                extension = extension & ~EXTENSION_DATE_ALARM
            self._write(REG_EXTENSION, bytes((extension,)))
            minute_value = 0x80 if minute is None else _byte_to_bcd(minute)
            hour_value = 0x80 if hour is None else _byte_to_bcd(hour)
            if day is not None:
                day_value = _byte_to_bcd(day)
            elif weekday is not None:
                day_value = 1 << weekday
            else:
                day_value = 0x80
            self._write(REG_ALARM, bytes((minute_value, hour_value, day_value)))
            self._write(REG_FLAG, bytes((_CLEAR_ALARM,)))
            self._set_alarm_irq(True)
        except Exception:
            self._set_alarm_irq(False)
            raise

    def _set_alarm_irq(self, enabled):
        self._update_bit(REG_CONTROL0, CONTROL_ALARM_IRQ, enabled)

    def _update_bit(self, reg, mask, enabled):
        current = self._read(reg, 1)[0]
        updated = (current | mask) if enabled else (current & ~mask)
        if updated != current:
            self._write(reg, bytes((updated,)))

    def _restore_after_set_time(self, control, original_error):
        try:
            self._write(REG_CONTROL0, bytes((control,)))
        except Exception as restore_error:
            raise RuntimeError(
                "RX8130 time write failed: %s; STOP restoration failed: %s" % (original_error, restore_error)
            ) from original_error

    def _read(self, reg, length):
        try:
            return self.i2c.readfrom_mem(self.addr, reg, length)
        except OSError as error:
            raise OSError("RX8130 read failed at 0x%02x register 0x%02x: %s" % (self.addr, reg, error)) from error

    def _write(self, reg, data):
        try:
            self.i2c.writeto_mem(self.addr, reg, data)
        except OSError as error:
            raise OSError("RX8130 write failed at 0x%02x register 0x%02x: %s" % (self.addr, reg, error)) from error


def _byte_to_bcd(value):
    return (value // 10 << 4) | (value % 10)


def _bcd_to_byte(value):
    tens = value >> 4
    ones = value & 0x0F
    if tens > 9 or ones > 9:
        raise InvalidTimeError("RX8130 register contains invalid BCD")
    return tens * 10 + ones


def _weekday_from_bits(value):
    if value == 0 or value & (value - 1):
        raise InvalidTimeError("RX8130 weekday register is invalid")
    weekday = 0
    while value > 1:
        value >>= 1
        weekday += 1
    return weekday


def _check_datetime(value):
    year, month, day, weekday, hour, minute, second, microsecond = value
    if not 0 <= year <= 9999:
        raise ValueError("year must be 0..9999")
    if not 1 <= month <= 12:
        raise ValueError("month must be 1..12")
    if not 0 <= weekday <= 6:
        raise ValueError("weekday must be 0..6")
    max_day = _MONTH_DAYS[month - 1]
    if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        max_day += 1
    if not 1 <= day <= max_day:
        raise ValueError("day is invalid for month/year")
    if not 0 <= hour <= 23:
        raise ValueError("hour must be 0..23")
    if not 0 <= minute <= 59:
        raise ValueError("minute must be 0..59")
    if not 0 <= second <= 59:
        raise ValueError("second must be 0..59")
    if microsecond != 0:
        raise ValueError("subsecond value must be 0")
