# SPDX-License-Identifier: MIT
# MicroPython VFS is synchronous; real SD I/O must run during panel BUSY.
# ruff: noqa: ASYNC230

"""Device test: refreshes the panel and creates/removes one new SD test file."""

import asyncio
import os
import time
import unittest

import papercolor
from machine import Pin
from papercolor_framebuf import BLACK, BLUE, GREEN, RED, WHITE, YELLOW, Canvas
from papercolor_sd import PaperColorSD

import ed2208_native as native

PATH = "/sd/.papercolor-coexist-eb73e2d.bin"


class CheckedSPI:
    """Check that the panel is deselected at every SD transfer."""

    def __init__(self, spi):
        self.spi = spi
        self.display_cs = Pin(papercolor.EPD_CS)
        self.transfers = 0

    def __getattr__(self, name):
        return getattr(self.spi, name)

    def check(self):
        assert self.display_cs.value() == 1
        self.transfers += 1

    def write(self, buffer):
        self.check()
        return self.spi.write(buffer)

    def read(self, length, fill=0):
        self.check()
        return self.spi.read(length, fill)

    def readinto(self, buffer, fill=0):
        self.check()
        return self.spi.readinto(buffer, fill)

    def write_readinto(self, source, destination):
        self.check()
        return self.spi.write_readinto(source, destination)


def expect_error(operation, kind, number=None):
    try:
        operation()
    except kind as error:
        if number is not None:
            assert error.args[0] == number
    else:
        raise AssertionError("operation unexpectedly succeeded")


def fail_card(spi, cs, baudrate):
    spi.init(baudrate=baudrate)
    assert native.sd_ready()
    raise OSError(5, "injected card initialization failure")


def sd_state(power):
    return (
        power.i2c.readfrom_mem(power.addr, 0x10, 1)[0] & 0x1A,
        power.i2c.readfrom_mem(power.addr, 0x11, 1)[0] & 0x18,
        power.i2c.readfrom_mem(power.addr, 0x14, 1)[0] & 0x0C,
    )


def draw(canvas, label):
    canvas.fill(WHITE)
    canvas.text(label, 16, 16, BLUE)
    for index, color in enumerate((BLACK, WHITE, YELLOW, RED, BLUE, GREEN)):
        canvas.rect(index * 100, 100, 100, 280, color, True)


async def exercise():
    assert not native.is_open()
    power = papercolor.power()
    original_display_power = power.is_display_power_enabled()
    original_sd = sd_state(power)
    spi = CheckedSPI(papercolor.spi())
    storage = PaperColorSD(power, spi)
    assert storage.card_present(), "approved SD card is absent"
    assert sd_state(power) == original_sd
    canvas = Canvas(rotation=1)
    created = False
    try:
        draw(canvas, "SHARED SPI: INITIALIZING SD")
        assert canvas.show()
        assert canvas.busy()
        failed = PaperColorSD(power, spi, card_factory=fail_card)
        expect_error(failed.open, OSError, 5)
        assert not native.sd_ready()
        assert native.spi_ready() and native.is_open()
        assert power.is_display_power_enabled()
        assert sd_state(power) == original_sd

        storage.open()
        storage.mount()
        before = set(os.listdir("/sd"))
        try:
            os.stat(PATH)
        except OSError as error:
            assert error.args[0] == 2
        else:
            raise RuntimeError("test path already exists; refusing to overwrite")
        assert native.sd_ready() and native.is_open()

        for sequence, baudrate in enumerate((100000, 400000, 1320000)):
            assert canvas.busy(), "SD transfer must start during physical panel BUSY"
            spi.init(baudrate=baudrate)
            payload = bytes(range(256)) * 15 + bytes([sequence]) * 256
            started = time.ticks_ms()
            with open(PATH, "wb") as file:
                created = True
                assert file.write(payload) == len(payload)
            os.sync()
            with open(PATH, "rb") as file:
                assert file.read() == payload
            assert canvas.busy(), "SD roundtrip must finish during physical panel BUSY"
            assert Pin(papercolor.SD_CS).value() == 1
            print("busy_sd_roundtrip", baudrate, len(payload), time.ticks_diff(time.ticks_ms(), started))
            await asyncio.sleep_ms(0)

        expect_error(canvas.close, OSError, 16)
        assert native.sd_ready()
        await canvas.wait()
        canvas.close()
        canvas = None
        assert not native.is_open() and native.sd_ready()
        with open(PATH, "rb") as file:
            assert file.read() == payload

        # Reverse ownership order: initialize the panel with SD still mounted.
        canvas = Canvas(rotation=1)
        draw(canvas, "SHARED SPI: PASS")
        assert canvas.show()
        assert canvas.busy()
        expect_error(lambda: spi.init(polarity=1), ValueError)
        expect_error(lambda: spi.write_readinto(b"\xff", bytearray(2)), ValueError)
        assert native.sd_ready() and native.is_open()
        with open(PATH, "rb") as file:
            assert file.read() == payload
        os.remove(PATH)
        created = False
        os.sync()
        assert set(os.listdir("/sd")) == before
        storage.close()
        assert sd_state(power) == original_sd
        assert not native.sd_ready() and native.spi_ready()
        assert native.is_open() and canvas.busy()
        assert power.is_display_power_enabled()
        expect_error(lambda: spi.write(b"\xff"), OSError)
        await canvas.wait()
        print("checked_sd_transfers", spi.transfers, "directory_preserved", True)
    finally:
        try:
            if created:
                os.remove(PATH)
                os.sync()
            storage.close()
        finally:
            if canvas is not None:
                await canvas.wait()
                canvas.close()
    assert not native.is_open() and not native.sd_ready()
    assert power.is_display_power_enabled() == original_display_power
    assert sd_state(power) == original_sd
    print("both_clients_closed", "pmic_restored", True)


class SharedSPITests(unittest.TestCase):
    def test_display_and_sd_coexistence(self):
        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
