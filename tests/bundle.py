# SPDX-License-Identifier: MIT

"""Approved interactive bundle test: press B during refresh; one new SD file."""

import asyncio
import os
import unittest

import papercolor
import record_sample
from machine import Pin
from papercolor_audio import Speaker
from papercolor_sd import PaperColorSD

import ed2208_native as native

PATH = "/sd/.papercolor-bundle-17.csv"


async def heartbeat():
    while True:
        print("bundle integration heartbeat")
        await asyncio.sleep_ms(5000)


async def exercise():
    power = papercolor.power()
    storage = PaperColorSD(power, papercolor.spi())
    assert storage.card_present(), "approved SD card absent"
    storage.open()
    storage.mount()
    try:
        try:
            os.stat(PATH)
        except OSError as error:
            assert error.args[0] == 2
        else:
            raise RuntimeError("test log exists; refusing to append to it")
    finally:
        storage.close()

    original_audio = Pin(45).value()
    speaker = Speaker(papercolor.i2c())
    pulse = asyncio.create_task(heartbeat())
    app = asyncio.create_task(record_sample.main(PATH))
    try:
        while not (native.is_open() and native.busy() and native.sd_ready()):
            if app.done():
                await app
                raise AssertionError("example ended before shared display/SD became active")
            await asyncio.sleep_ms(5)
        try:
            speaker.open()
            assert native.busy() and native.sd_ready()
            assert Pin(46).value() == 0
            print("native audio allocated during display BUSY with SD mounted:", speaker._stream)
        finally:
            speaker.close()
        assert Pin(45).value() == original_audio and Pin(46).value() == 0
        record, during_refresh = await app
        assert during_refresh, "physical B press did not occur during refresh"
        assert not native.is_open() and not native.sd_ready()
        storage.open()
        storage.mount()
        try:
            with open(PATH) as log:  # noqa: ASYNC230 - MicroPython VFS is synchronous.
                assert log.read() == record
            fields = record.strip().split(",")
            assert len(fields) == 3
            assert -45 <= float(fields[1]) <= 130 and 0 <= float(fields[2]) <= 100
            print("verified SD sample", record.strip())
        finally:
            storage.close()
    finally:
        app.cancel()
        try:
            await app
        except asyncio.CancelledError:
            pass
        finally:
            pulse.cancel()
            try:
                await pulse
            except asyncio.CancelledError:
                pass
            speaker.close()
            storage.open()
            storage.mount()
            try:
                try:
                    os.remove(PATH)
                except OSError as error:
                    if error.args[0] != 2:
                        raise
                    print("no test log was created")
                os.sync()
            finally:
                storage.close()


class BundleTests(unittest.TestCase):
    def test_interactive_sample_with_shared_resources(self):
        asyncio.run(exercise())


if __name__ == "__main__":
    unittest.main()
