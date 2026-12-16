# SPDX-License-Identifier: MIT

"""Explicit peripheral cleanup before recoverable ESP deep sleep, never PMIC off."""

import os

import esp32
import machine
import papercolor


async def prepare(display=None, peripherals=()):
    """Caller first stops producers/closes files; supplied close order is honored."""
    os.sync()
    for peripheral in peripherals:
        peripheral.close()
    if display is not None:
        await display.wait()
        display.close()


async def deepsleep(milliseconds, display=None, peripherals=(), wake_pin=None):
    """Use a mandatory timer fallback, optionally one active-low RTC/button pin."""
    if milliseconds <= 0:
        raise ValueError("a positive fallback sleep duration is required")
    if wake_pin not in (None, papercolor.RTC_IRQ, papercolor.BUTTON_A, papercolor.BUTTON_B, papercolor.BUTTON_C):
        raise ValueError("wake_pin must be RTC_IRQ or a board button")
    pin = None if wake_pin is None else machine.Pin(wake_pin, machine.Pin.IN, machine.Pin.PULL_UP)
    if pin is not None and not pin.value():
        raise RuntimeError("wake input is already active; sleep cancelled")
    await prepare(display, peripherals)
    if pin is not None and not pin.value():
        raise RuntimeError("wake input became active during cleanup; sleep cancelled")
    esp32.wake_on_ext1((), False)
    esp32.wake_on_ext0(pin, False)
    try:
        machine.deepsleep(milliseconds)
    except BaseException as error:
        try:
            esp32.wake_on_ext0(None, False)
        except (OSError, ValueError, RuntimeError) as cleanup_error:
            raise RuntimeError(f"sleep failed: {error}; wake cleanup failed: {cleanup_error}") from error
        raise
    esp32.wake_on_ext0(None, False)
    raise RuntimeError("machine.deepsleep unexpectedly returned")
