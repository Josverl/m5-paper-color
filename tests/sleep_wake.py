# SPDX-License-Identifier: MIT
# ruff: noqa: ASYNC230

"""Temporary main.py for approved two-phase deep-reset qualification; never loops."""

import asyncio
import json
import os
import time

import machine
import papercolor
import papercolor_sleep
from papercolor_rgb import RGBLEDs
from papercolor_sd import PaperColorSD
from rx8130 import RX8130
from sht4x import SHT4X

OWNER = "papercolor-sleep-16"
PATH = "/sd/.papercolor-sleep-16.bin"
PAYLOAD = b"papercolor-sleep-16\x00" + bytes(range(256))
PMIC_REGS = (0x10, 0x14, 0x16, 0x18, 0x19)


def save(state):
    machine.RTC().memory(json.dumps(state).encode())


def load():
    raw = machine.RTC().memory()
    if not raw:
        return None
    state = json.loads(raw)
    assert state["owner"] == OWNER, "RTC memory belongs to another application"
    return state


def pmic_state(power):
    return bytes(power.i2c.readfrom_mem(power.addr, reg, 1)[0] for reg in PMIC_REGS)


def seconds(value):
    return time.mktime((value[0], value[1], value[2], value[4], value[5], value[6], value[3], 0))


def restore(state):
    if state["rtc_armed"]:
        RX8130(papercolor.i2c()).restore_alarm(bytes(state["alarm"]))
        papercolor.power().restore_rtc_wake(bytes(state["pmic"]))
        state["rtc_armed"] = False
        save(state)


async def prepare_timer(state):
    from papercolor_audio import Speaker
    from papercolor_framebuf import BLUE, WHITE, Canvas
    from papercolor_grove import Grove

    import ed2208_native as native

    power = papercolor.power()
    storage = PaperColorSD(power, papercolor.spi())
    speaker = Speaker(papercolor.i2c())
    grove = Grove(power)
    leds = RGBLEDs(power)
    canvas = None
    try:
        storage.open()
        storage.mount()
        try:
            os.stat(PATH)
        except OSError as error:
            assert error.args[0] == 2
        else:
            raise RuntimeError("sleep test file exists; refusing to overwrite")
        state["file_created"] = True
        save(state)
        with open(PATH, "wb") as file:
            assert file.write(PAYLOAD) == len(PAYLOAD)
        speaker.open()
        grove.open()
        leds.open()
        leds.set(((0, 0, 4), (0, 0, 0)))
        canvas = Canvas(rotation=1)
        canvas.fill(WHITE)
        canvas.text("PERIPHERAL-AWARE SLEEP", 24, 24, BLUE)
        assert canvas.show() and canvas.busy()
        original_unmount = storage.unmount

        def fail_unmount():
            raise OSError("injected unmount failure")

        storage.unmount = fail_unmount
        try:
            try:
                await papercolor_sleep.prepare(canvas, (storage,))
            except OSError as error:
                assert "injected unmount failure" in str(error)
            else:
                raise AssertionError("failed unmount did not abort cleanup")
            assert power.is_sd_power_enabled() and native.sd_ready()
            assert canvas.busy() and power.is_display_power_enabled()
            with open(PATH, "rb") as file:
                assert file.read() == PAYLOAD
            print("failed unmount: card readable/powered; panel BUSY preserved")
        finally:
            storage.unmount = original_unmount
        await papercolor_sleep.prepare(canvas, (speaker, storage, leds, grove))
        canvas = None
        assert not native.is_open() and not native.sd_ready()
        assert machine.Pin(45).value() == 0 and machine.Pin(46).value() == 0
        print("physical refresh finished; SD unmounted; audio muted/released")
    finally:
        speaker.close()
        storage.close()
        leds.close()
        grove.close()
        if canvas is not None:
            await canvas.wait()
            canvas.close()


async def enter(state):
    power = papercolor.power()
    clock = RX8130(papercolor.i2c())
    if state["mode"] == "timer":
        await prepare_timer(state)
    wake_pin = None
    milliseconds = 2000
    if state["mode"] == "rtc":
        state["rtc_armed"] = True
        save(state)
        assert power.prepare_rtc_wake() == bytes(state["pmic"])
        now = clock.datetime()
        minute = (now[5] + 1) % 60
        hour = (now[4] + (minute == 0)) % 24
        clock.set_alarm(minute=minute, hour=hour)
        wake_pin = papercolor.RTC_IRQ
        milliseconds = 70000
    elif state["mode"] == "button":
        wake_pin = papercolor.BUTTON_B
        milliseconds = 15000
    state["started"] = seconds(clock.datetime())
    state["status"] = "ARMED"
    save(state)
    print("entering", state["mode"], "fallback ms", milliseconds)
    await papercolor_sleep.deepsleep(milliseconds, wake_pin=wake_pin)


def start(mode):
    assert mode in ("timer", "rtc", "button")
    previous = load()
    assert previous is None or previous["status"] == "PASS", "handle previous interrupted/failed run first"
    power = papercolor.power()
    clock = RX8130(papercolor.i2c())
    state = {
        "owner": OWNER,
        "mode": mode,
        "status": "PREPARING",
        "alarm": list(clock.alarm_state()),
        "pmic": list(pmic_state(power)),
        "power": power.get_power_config(),
        "rtc_armed": False,
        "file_created": False,
    }
    save(state)
    try:
        asyncio.run(enter(state))
    except BaseException as error:
        restore(state)
        state["status"] = "ERROR"
        state["error"] = str(error)
        save(state)
        raise


def indicate_wake(power):
    leds = RGBLEDs(power)
    try:
        leds.open()
        leds.set(((0, 16, 0), (0, 16, 0)))
        started = time.ticks_ms()
        time.sleep_ms(2000)
        return time.ticks_diff(time.ticks_ms(), started)
    finally:
        leds.close()


def boot():
    state = load()
    if state is None or state["status"] in ("PASS", "ERROR"):
        return
    try:
        assert state["status"] == "ARMED", "interrupted sleep preparation"
        clock = RX8130(papercolor.i2c())
        state["reset"] = machine.reset_cause()
        state["wake"] = machine.wake_reason()
        state["elapsed"] = seconds(clock.datetime()) - state["started"]
        state["alarm_fired"] = clock.alarm_active()
        restore(state)
        assert state["reset"] == machine.DEEPSLEEP_RESET, "interrupted rather than sleep-woken"
        expected = machine.TIMER_WAKE if state["mode"] == "timer" else machine.EXT0_WAKE
        assert state["wake"] == expected, "fallback timer is not an external-wake pass"
        if state["mode"] == "rtc":
            assert state["alarm_fired"]
        power = papercolor.power()
        assert power.get_power_config() == state["power"]
        assert pmic_state(power) == bytes(state["pmic"])
        if state["file_created"]:
            storage = PaperColorSD(power, papercolor.spi())
            try:
                storage.open()
                storage.mount()
                with open(PATH, "rb") as file:
                    assert file.read() == PAYLOAD
                os.remove(PATH)
                state["file_created"] = False
                os.sync()
            finally:
                storage.close()
        temperature, humidity = SHT4X(papercolor.i2c()).measure()
        state["temperature"] = temperature
        state["humidity"] = humidity
        state["led_ms"] = indicate_wake(power)
        state["module"] = papercolor_sleep.__file__
        state["status"] = "PASS"
        save(state)
        print("SLEEP WAKE PASS", state)
    except BaseException as error:
        restore(state)
        state["status"] = "ERROR"
        state["error"] = str(error)
        save(state)
        raise


if __name__ == "__main__":
    boot()
