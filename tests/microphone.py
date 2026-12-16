# SPDX-License-Identifier: MIT

"""Device lifecycle tests and an explicit, RAM-only two-second capture."""

import array
import json
import math
import time
import unittest

import papercolor
from machine import Pin
from papercolor_audio import Microphone, Speaker, _new_input, audio_power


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
            raise OSError("injected ADC initialization failure")
        return self.bus.writeto_mem(address, register, data)


class InterruptedInput:
    def __init__(self):
        self.stream = _new_input()

    def readinto(self, buffer):
        raise KeyboardInterrupt

    def deinit(self):
        self.stream.deinit()


class MicrophoneTests(unittest.TestCase):
    def setUp(self):
        self.original_power = Pin(papercolor.AUDIO_POWER).value()
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        self.bus = papercolor.i2c()

    def tearDown(self):
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        assert Pin(papercolor.AUDIO_POWER).value() == self.original_power

    def test_codec_failure_cleanup(self):
        mic = Microphone(FailCodecOnce(self.bus))
        try:
            expect_error(OSError, mic.open)
        finally:
            mic.close()

    def test_interruption_ownership_and_shared_rail(self):
        keeper = object()
        audio_power.acquire(keeper)
        mic = Microphone(self.bus, input_factory=InterruptedInput)
        competitor = Speaker(self.bus)
        try:
            mic.open()
            expect_error(RuntimeError, competitor.open)
            expect_error(KeyboardInterrupt, lambda: mic.readinto(bytearray(4)))
            assert Pin(papercolor.AUDIO_POWER).value() == 1
            assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        finally:
            try:
                competitor.close()
                mic.close()
            finally:
                audio_power.release(keeper)


def channel_stats(samples, channel):
    count = len(samples) // 2
    total = 0
    squares = 0
    low = 32767
    high = -32768
    clipped = 0
    for index in range(channel, len(samples), 2):
        value = samples[index]
        total += value
        squares += value * value
        low = min(low, value)
        high = max(high, value)
        if abs(value) >= 32760:
            clipped += 1
    mean = total / count
    return {
        "channel": channel,
        "min": low,
        "max": high,
        "mean": mean,
        "rms": math.sqrt(max(0, squares / count - mean * mean)),
        "clipped": clipped,
    }


def capture(reference=None):
    """Return numerical summaries only; clear sample buffers even after failure."""
    warmup = array.array("h", b"\x00" * 16000)
    samples = array.array("h", b"\x00" * 128000)
    mic = Microphone(papercolor.i2c())
    original_power = Pin(papercolor.AUDIO_POWER).value()
    try:
        try:
            opened = time.ticks_ms()
            mic.open()
            print("native capture configuration:", mic._stream)
            for register, expected in ((0x02, 0xC1), (0x08, 0x10), (0x11, 0x60), (0x43, 0x1B), (0x44, 0x00)):
                actual = papercolor.i2c().readfrom_mem(papercolor.ES7210_ADDR, register, 1)[0]
                assert actual == expected
            assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
            assert mic.readinto(warmup) == 16000
            start = time.ticks_ms()
            assert mic.readinto(samples) == 128000
            elapsed = time.ticks_diff(time.ticks_ms(), start)
        finally:
            mic.close()
        active_ms = time.ticks_diff(time.ticks_ms(), opened)
        assert active_ms < 5000
        assert 1850 <= elapsed <= 2200
        assert Pin(papercolor.SPEAKER_ENABLE).value() == 0
        assert Pin(papercolor.AUDIO_POWER).value() == original_power
        result = {
            "frames": len(samples) // 2,
            "sample_rate": 16000,
            "elapsed_ms": elapsed,
            "active_ms": active_ms,
            "channels": [channel_stats(samples, channel) for channel in (0, 1)],
        }
        if reference is not None:
            responsive = []
            for current, quiet in zip(result["channels"], reference["channels"]):
                if current["rms"] > max(quiet["rms"] * 3, quiet["rms"] + 16):
                    responsive.append(current["channel"])
                    assert current["max"] - current["min"] > 64
                    assert current["clipped"] < result["frames"] // 100
            assert responsive, "no nonconstant, unclipped stimulus contrast"
            result["responsive_channels"] = responsive
        print("MIC_STATS", json.dumps(result))
        return result
    finally:
        for buffer in (warmup, samples):
            for index in range(len(buffer)):
                buffer[index] = 0


if __name__ == "__main__":
    unittest.main()
