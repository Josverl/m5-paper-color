# Audio: ES8311, ES7210, microphone, AW8737A

## Hardware

The board has an ES8311 codec at **0x18**, ES7210 microphone ADC at **0x40**,
an analog MEMS microphone, and an AW8737A amplifier driving a 1 W / 8 ohm speaker.
See the [audio pin map](../hardware/pinout.md).

- [Official board specification](https://docs.m5stack.com/en/core/PaperColor).
- [ES8311 PDF](https://m5stack.oss-cn-shenzhen.aliyuncs.com/resource/docs/products/atom/Atomic%20Echo%20Base/ES8311.pdf).
- [ES7210 manufacturer product brief](http://www.everest-semi.com/pdf/ES7210%20PB.pdf).
- [Schematic](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1239/C151-SCH_PaperColor_V0.5_SCH_PDF_20260424_EN_2026_04_24_11_01_17.pdf).

## Exact-board source references

[M5Unified.inl](../../upstream/m5stack/M5Unified/src/M5Unified.inl)
([original](https://github.com/m5stack/M5Unified/blob/master/src/M5Unified.inl))
contains `_speaker_enabled_cb_papercolor` and
`_microphone_enabled_cb_papercolor`, including register sequences and power
enables. Prefer these exact-board paths over another product's ES8311 setup.

Source-confirmed details:

- GPIO45 supplies both audio chips and the microphone.
- GPIO46 enables the speaker amplifier.
- The PaperColor playback sequence configures the ES8311 clock manager to use
  **BCLK as its clock source**; the wiring also exposes MCLK.
- The microphone callback configures ES7210, not an ES8311 microphone input.

The advertising term "AEC" is not proof that arbitrary I2S capture produces
echo-cancelled samples. Confirm channel routing, reference channel availability,
and any required signal processing before claiming AEC support.

## MicroPython options and caveats

[UiFlow2 native bindings](../../upstream/m5stack/uiflow-micropython/m5stack/cmodules/m5unified)
wrap the vendor speaker/microphone services, but depend on its firmware.

[Micropython-ES8311-Library](https://github.com/raptor09010/Micropython-ES8311-Library)
is included as a [reference submodule](../../upstream/micropython/Micropython-ES8311-Library).
Its [actual driver](../../upstream/micropython/Micropython-ES8311-Library/ES8311_micropython/lib/es8311.py)
is a **playback-only adaptation candidate**, not a safe PaperColor drop-in:

- At module import it creates `Pin(9, Pin.OUT)` and drives it high for its own
  amplifier. **PaperColor GPIO9 is Button B**, not amplifier enable.
- It creates its own I2C bus and PWM MCLK with generic pin defaults.
- It does not configure ES7210 capture.
- Its clock strategy differs from the exact-board M5Unified sequence.

Do not import that example unchanged on PaperColor. Refactor pin/bus ownership
and power sequencing before any device test; the submodule is left unmodified.

The current [MicroPython I2S documentation](https://docs.micropython.org/en/latest/library/machine.I2S.html)
documents TX/RX and an `mck` option, with MCLK at 256 times sample rate. These
are development-branch docs: verify the actual firmware's supported arguments
and ESP32-S3 behavior instead of assuming older releases have the same API.

## Device acceptance points

Begin with low-volume playback, then capture with the amplifier disabled.
Verify sample rate, word width, channel selection, clock ratios, and shutdown
ordering. Test shared-clock playback/capture only after each direction works
alone. DMA/I2S and codec register control are separate responsibilities.

## Qualified explicit playback

[papercolor_audio](../../romfs/lib/papercolor_audio.py) provides a small
`Speaker`, using the existing shared internal bus and native `machine.I2S`.
Importing it does not configure GPIOs, power, clocks or a codec. It does not
import the unsafe generic candidate or its GPIO9/PWM setup.

```python
import papercolor
from papercolor_audio import Speaker

speaker = Speaker(papercolor.i2c())
try:
    speaker.open()
    speaker.write(pcm)  # Little-endian signed-16 stereo, 44,100 frames/second.
finally:
    speaker.close()
```

`pcm` may be a byte buffer or native signed-16 array containing complete stereo
frames. The blocking write returns its byte count and waits for the configured
DMA tail before muting the amplifier. Keep PCM amplitudes low for first use.
Configuration uses GPIO40 BCLK, 41 WS, 38 data, 42 MCLK, I2S0, 16-bit stereo
at 44.1 kHz. The ES8311 uses the exact-board BCLK-source/multiplier sequence,
explicit 16-bit serial input, and conservative **-16 dB** DAC gain instead of
the vendor callback's +16 dB. No native firmware extension was necessary.

`audio_power` is the one shared GPIO45 lease manager. Cooperating audio users
must use that same manager; the last release restores the original rail level.
Do not create independent managers or mix unmanaged audio/I2S code with it.
Clock ownership is exclusive: a second audio stream is rejected before it
can replace the first. The amplifier stays muted at startup, between writes,
on close and on errors; codec/I2S failures are surfaced after cleanup.
The driver never drives Button B / GPIO9.

The [hardware report](../firmware/testing.md#es8311-speaker-qualification-2026-12-16)
records three passing device cases, physical Button B events, hardware
readbacks, failure/interruption cleanup and actual confirmation of the
1.5-second low/high tones. Shorter/softer tones were not listening-qualified;
runtime configuration is not an external clock measurement. ES7210 capture
and simultaneous playback/capture remain separate work.
