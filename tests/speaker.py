# SPDX-License-Identifier: MIT

"""Approved device test: two quiet 1.5-second tones, then press/release B."""

import array
import math
import time
import unittest

import papercolor
from machine import Pin
from papercolor_audio import Speaker, _new_output, audio_power
from papercolor_buttons import PRESS, RELEASE, Button


def tone(period, amplitude):
    frames = 66150
    samples = array.array("h", b"\x00" * (frames * 4))
    for frame in range(frames):
        envelope = min(1, frame / 220, (frames - frame - 1) / 220)
        value = int(32767 * amplitude * envelope * math.sin(2 * math.pi * frame / period))
        samples[frame * 2] = value
        samples[frame * 2 + 1] = value
    return samples


def expect_error(kind, operation):
    try:
        operation()
    except kind:
        return
    raise AssertionError("expected operation to fail")


class FailCodecOnce:
    def __init__(self, bus):
        self.bus = bus
        self.failed = False

    def writeto_mem(self, address, register, data):
        if not self.failed:
            self.failed = True
            raise OSError("injected codec initialization failure")
        return self.bus.writeto_mem(address, register, data)


class InterruptedOutput:
    def __init__(self):
        self.output = _new_output()

    def write(self, data):
        raise KeyboardInterrupt

    def deinit(self):
        self.output.deinit()


class SpeakerTests(unittest.TestCase):
    def setUp(self):
        self.original_power = Pin(papercolor.AUDIO_POWER).value()
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        self.bus = papercolor.i2c()

    def tearDown(self):
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        assert Pin(papercolor.AUDIO_POWER).value() == self.original_power

    def test_1_playback_and_shared_rail(self):
        keeper = object()
        audio_power.acquire(keeper)
        speaker = Speaker(self.bus)
        try:
            speaker.open()
            print("native clock/sample configuration:", speaker._output)
            for register, expected in ((0x01, 0xB5), (0x02, 0x18), (0x09, 0x0C), (0x32, 0x9F)):
                actual = self.bus.readfrom_mem(papercolor.ES8311_ADDR, register, 1)[0]
                print("ES8311 register", hex(register), hex(actual))
                assert actual == expected
            assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
            competitor = Speaker(self.bus)
            try:
                expect_error(RuntimeError, competitor.open)
            finally:
                competitor.close()
            for period, amplitude in ((100, 0.04), (50, 0.05)):
                pcm = tone(period, amplitude)
                print("playing", 44100 // period, "Hz, amplitude", amplitude, "for 1500 ms")
                start = time.ticks_ms()
                assert speaker.write(pcm) == len(pcm) * 2
                elapsed = time.ticks_diff(time.ticks_ms(), start)
                print("PCM transfer/drain elapsed ms", elapsed)
                assert 1450 <= elapsed <= 1900
                assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
                time.sleep_ms(1000)
        finally:
            try:
                speaker.close()
                assert Pin(papercolor.AUDIO_POWER).value() == 1
            finally:
                audio_power.release(keeper)
        print("playback closed without cutting the other audio power lease")

    def test_2_failure_cleanup(self):
        speaker = Speaker(FailCodecOnce(self.bus))
        try:
            expect_error(OSError, speaker.open)
        finally:
            speaker.close()
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        assert Pin(papercolor.AUDIO_POWER).value() == self.original_power

        speaker = Speaker(self.bus, output_factory=InterruptedOutput)
        try:
            speaker.open()
            expect_error(KeyboardInterrupt, lambda: speaker.write(b"\x00" * 4))
            assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
            assert Pin(papercolor.AUDIO_POWER).value() == self.original_power
        finally:
            speaker.close()
        print("codec failure and interrupted real-I2S write released clocks/power")

    def test_3_button_b_with_audio_open(self):
        speaker = Speaker(self.bus)
        button = Button(Pin(papercolor.BUTTON_B, Pin.IN, Pin.PULL_UP), name="B")
        try:
            speaker.open()
            start = time.ticks_ms()
            next_notice = start
            pressed = False
            print("Press and release Button B now; amplifier remains muted")
            while time.ticks_diff(time.ticks_ms(), start) < 120000:
                now = time.ticks_ms()
                button.update(now)
                event = button.pop_event()
                if event == PRESS:
                    pressed = True
                    print("Button B PRESS")
                elif event == RELEASE and pressed:
                    print("Button B RELEASE")
                    return
                if time.ticks_diff(now, next_notice) >= 0:
                    print("waiting for physical Button B press/release")
                    next_notice = time.ticks_add(now, 1000)
                time.sleep_ms(5)
            raise AssertionError("physical Button B press/release not observed")
        finally:
            button.close()
            speaker.close()


unittest.main()
