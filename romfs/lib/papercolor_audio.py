# SPDX-FileCopyrightText: 2021 M5Stack
# SPDX-License-Identifier: MIT
# ruff: noqa: BLE001

"""Explicit audio leases/streams; cleanup collects and raises every failure."""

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


def _new_input():
    return I2S(
        1,
        sck=Pin(papercolor.AUDIO_BCLK),
        ws=Pin(papercolor.AUDIO_WS),
        sd=Pin(papercolor.AUDIO_DIN),
        mck=Pin(papercolor.AUDIO_MCLK),
        mode=I2S.RX,
        bits=16,
        format=I2S.STEREO,
        rate=16000,
        ibuf=4096,
    )


class _AudioStream:
    """Share the physical rail/clock lifecycle, not simultaneous TX/RX."""

    def __init__(self, i2c, power, stream_factory, address):
        self._i2c = i2c
        self._power = power
        self._stream_factory = stream_factory
        self._address = address
        self._stream = None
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
            self._stream = self._stream_factory()
            self._configure()
            self._active = True
        except BaseException as error:
            self._close_after_error(error)
            raise
        return self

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
                self._stop_codec()
            except Exception as error:
                failures.append(f"codec standby: {error}")
        if self._stream is not None:
            try:
                self._stream.deinit()
                self._stream = None
            except Exception as error:
                failures.append(f"I2S release: {error}")
        if self._stream is None:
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
            raise RuntimeError(f"audio cleanup failed: {'; '.join(failures)}")

    def _write(self, register, value):
        self._i2c.writeto_mem(self._address, register, bytes((value,)))

    def _configure(self):
        raise NotImplementedError

    def _stop_codec(self):
        raise NotImplementedError

    def _close_after_error(self, error):
        try:
            self.close()
        except Exception as cleanup_error:
            raise RuntimeError(f"audio operation failed: {error}; cleanup failed: {cleanup_error}") from error


class Speaker(_AudioStream):
    """Blocking 44.1 kHz stereo signed-16 PCM; the amplifier is otherwise muted."""

    def __init__(self, i2c, power=audio_power, output_factory=_new_output):
        super().__init__(i2c, power, output_factory, papercolor.ES8311_ADDR)

    def _configure(self):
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

    def _stop_codec(self):
        self._write(0x12, 0x02)

    def write(self, pcm):
        if not self._active:
            raise RuntimeError("speaker is not open")
        output = self._stream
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


class Microphone(_AudioStream):
    """Explicit ES7210 capture into caller-owned 16 kHz stereo signed-16 buffers."""

    def __init__(self, i2c, power=audio_power, input_factory=_new_input):
        super().__init__(i2c, power, input_factory, papercolor.ES7210_ADDR)

    def _configure(self):
        self._write(0x00, 0xFF)
        sleep_ms(10)
        for register, value in (
            (0x00, 0x41),
            (0x01, 0x1F),
            (0x06, 0x00),
            (0x07, 0x20),
            (0x08, 0x10),
            (0x09, 0x30),
            (0x0A, 0x30),
            (0x20, 0x0A),
            (0x21, 0x2A),
            (0x22, 0x0A),
            (0x23, 0x2A),
            (0x02, 0xC1),
            (0x04, 0x01),
            (0x05, 0x00),
            (0x11, 0x60),
            (0x40, 0x42),
            (0x41, 0x70),
            (0x42, 0x70),
            (0x43, 0x1B),
            (0x44, 0x00),
            (0x45, 0x00),
            (0x46, 0x00),
            (0x47, 0x00),
            (0x48, 0x00),
            (0x49, 0x00),
            (0x4A, 0x00),
            (0x4B, 0x00),
            (0x4C, 0xFF),
            (0x01, 0x14),
        ):
            self._write(register, value)
        sleep_ms(20)

    def _stop_codec(self):
        self._write(0x00, 0xFF)

    def readinto(self, buffer):
        if not self._active:
            raise RuntimeError("microphone is not open")
        stream = self._stream
        assert stream is not None
        buffer = memoryview(buffer)
        length = len(buffer) * buffer.itemsize
        if length % 4:
            raise ValueError("capture buffer must contain complete stereo signed-16 frames")
        try:
            received = stream.readinto(buffer)
            if received != length:
                raise OSError("incomplete I2S capture")
            return received
        except BaseException as error:
            self._close_after_error(error)
            raise
