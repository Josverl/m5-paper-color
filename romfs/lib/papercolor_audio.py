# SPDX-FileCopyrightText: 2021 M5Stack
# SPDX-License-Identifier: MIT
# ruff: noqa: BLE001

"""Explicit audio leases/playback; cleanup collects and raises every failure."""

from time import sleep_ms

import papercolor
from machine import I2S, Pin


class AudioPower:
    """Keep GPIO45 powered until the last cooperating audio user releases it."""

    def __init__(self):
        self._users = set()
        self._pin = None
        self._original = False
        self._clock_owner = None

    def acquire(self, owner):
        if owner in self._users:
            raise RuntimeError("audio power already acquired by this owner")
        if not self._users:
            pin = Pin(papercolor.AUDIO_POWER)
            self._original = bool(pin.value())
            self._pin = pin
        self._users.add(owner)
        try:
            if len(self._users) == 1:
                assert self._pin is not None
                self._pin.init(Pin.OUT, value=1)
                sleep_ms(50)
        except BaseException:
            self.release(owner)
            raise

    def release(self, owner):
        if owner not in self._users:
            raise RuntimeError("audio power is not owned by this user")
        if len(self._users) == 1:
            assert self._pin is not None
            self._pin.value(self._original)
        self._users.remove(owner)

    def claim_i2s(self, owner):
        if self._clock_owner is not None:
            raise RuntimeError("PaperColor audio clocks are already owned")
        self._clock_owner = owner

    def release_i2s(self, owner):
        if self._clock_owner is not owner:
            raise RuntimeError("PaperColor audio clocks are not owned by this user")
        self._clock_owner = None


audio_power = AudioPower()


def _new_output():
    return I2S(
        0,
        sck=Pin(papercolor.AUDIO_BCLK),
        ws=Pin(papercolor.AUDIO_WS),
        sd=Pin(papercolor.AUDIO_DOUT),
        mck=Pin(papercolor.AUDIO_MCLK),
        mode=I2S.TX,
        bits=16,
        format=I2S.STEREO,
        rate=44100,
        ibuf=4096,
    )


class Speaker:
    """Blocking 44.1 kHz stereo signed-16 PCM; the amplifier is otherwise muted."""

    def __init__(self, i2c, power=audio_power, output_factory=_new_output):
        self._i2c = i2c
        self._power = power
        self._output_factory = output_factory
        self._output = None
        self._amp = None
        self._leased = False
        self._clocked = False
        self._active = False

    def open(self):
        if self._active:
            return self
        if self._clocked:
            raise RuntimeError("close the previous incomplete audio session first")
        try:
            self._power.claim_i2s(self)
            self._clocked = True
            amp = Pin(papercolor.SPEAKER_ENABLE)
            if amp.value():
                raise RuntimeError("speaker amplifier is already enabled")
            self._amp = amp
            amp.init(Pin.OUT, value=0)
            self._power.acquire(self)
            self._leased = True
            self._output = self._output_factory()
            # M5Unified board sequence, with explicit 16-bit input and -16 dB gain.
            for register, value in (
                (0x00, 0x80),
                (0x01, 0xB5),
                (0x02, 0x18),
                (0x09, 0x0C),
                (0x0D, 0x01),
                (0x12, 0x00),
                (0x13, 0x10),
                (0x32, 0x9F),
                (0x37, 0x08),
            ):
                self._write(register, value)
            self._active = True
        except BaseException as error:
            self._close_after_error(error)
            raise
        return self

    def write(self, pcm):
        if not self._active:
            raise RuntimeError("speaker is not open")
        output = self._output
        amp = self._amp
        assert output is not None and amp is not None
        pcm = memoryview(pcm)
        length = len(pcm) * pcm.itemsize
        if length % 4:
            raise ValueError("PCM must contain complete stereo signed-16 frames")
        try:
            amp.value(1)
            written = output.write(pcm)
            if written != length:
                raise OSError("incomplete I2S PCM write")
            # DMA can still hold 4096 bytes; auto-clear supplies silence afterward.
            sleep_ms(30)
            amp.value(0)
            return written
        except BaseException as error:
            self._close_after_error(error)
            raise

    def close(self):
        self._active = False
        failures = []
        if self._amp is not None:
            try:
                self._amp.value(0)
            except Exception as error:
                failures.append(f"amplifier mute: {error}")
        if self._leased:
            try:
                self._write(0x12, 0x02)
            except Exception as error:
                failures.append(f"DAC power-down: {error}")
        if self._output is not None:
            try:
                self._output.deinit()
                self._output = None
            except Exception as error:
                failures.append(f"I2S release: {error}")
        if self._output is None:
            if self._leased:
                try:
                    self._power.release(self)
                    self._leased = False
                except Exception as error:
                    failures.append(f"audio power release: {error}")
            if self._clocked:
                self._power.release_i2s(self)
                self._clocked = False
        if failures:
            raise RuntimeError(f"speaker cleanup failed: {'; '.join(failures)}")

    def _write(self, register, value):
        self._i2c.writeto_mem(papercolor.ES8311_ADDR, register, bytes((value,)))

    def _close_after_error(self, error):
        try:
            self.close()
        except Exception as cleanup_error:
            raise RuntimeError(f"speaker operation failed: {error}; cleanup failed: {cleanup_error}") from error
