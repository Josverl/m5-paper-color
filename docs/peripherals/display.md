# ED2208-DOA / EL040EF1 color e-paper

## Identity and authoritative references

- [PaperColor display specification](https://docs.m5stack.com/en/core/PaperColor):
  4-inch E Ink Spectra 6, 400 x 600 native pixels; typical refresh approximately
  15-30 seconds.
- [M5GFX exact-panel driver](https://github.com/m5stack/M5GFX/blob/master/src/lgfx/v1/panel/Panel_ED2208.inl)
  and [header / initialization table](https://github.com/m5stack/M5GFX/blob/master/src/lgfx/v1/panel/Panel_ED2208.hpp).
- Local [implementation](../../upstream/m5stack/M5GFX/src/lgfx/v1/panel/Panel_ED2208.inl),
  [header](../../upstream/m5stack/M5GFX/src/lgfx/v1/panel/Panel_ED2208.hpp),
  and [board configuration](../../upstream/m5stack/M5GFX/src/board_detect/m5/generated/esp32s3_board_data.hpp).
- [Factory firmware](https://github.com/m5stack/M5PaperColor-UserDemo),
  [local source](../../upstream/m5stack/M5PaperColor-UserDemo).

## Source-confirmed protocol properties

| Property | Pinned M5GFX behavior |
| --- | --- |
| Interface | Write-oriented SPI, 4 MHz board configuration |
| Native geometry | 400 x 600; rotate for 600 x 400 landscape |
| BUSY | Active-low on GPIO11 |
| Reset | GPIO12; controller reset used to wake from deep sleep |
| Data format | Two 4-bit native palette indices packed per byte |
| Palette indices | Black `0`, white `1`, yellow `2`, red `3`, blue `5`, green `6` |
| Refresh | AUTO sequence includes power-on, refresh, power-off and, when reset is available, deep sleep |
| Timeout reference | 40-second refresh timeout in the pinned header, not a universal electrical guarantee |
| Power prerequisite | M5PM1 PYG0 controls the display rail |

These details come from the pinned code, not from a complete public panel
programming datasheet. Do not substitute generic monochrome, seven-color ACeP,
or a different-size Spectra driver's initialization sequence without validation.

## MicroPython implementation direction

No exact-panel standalone MicroPython package was found in the recorded
CheckMIM searches. UiFlow2 provides a firmware-integrated `M5.Lcd` route;
its C bindings are [included in the vendor source](../../upstream/m5stack/uiflow-micropython/m5stack/cmodules/m5unified/m5unified_gfx.c).
That is different from a `.py` driver for generic MicroPython.

Keep the panel implementation in C/C++, preferably through a thin external
MicroPython binding around the existing M5GFX driver. Do not port the protocol
to Python. Separate initialization, pixel upload, refresh start, bounded BUSY
completion and sleep; coordinate the shared SD bus and PMIC rail across native
and Python clients, not just independent SPI objects.

The [optional display-framework design](../software/display-frameworks.md)
evaluates a GUI-free drawing API, nano-gui then LVGL, and the original micro-gui
option. It covers native buffer ownership, cooperative refresh, build options
and the dependency-linked Beads plan; u8g2 is conditional on measured RAM need.
The original [native hardware proof](../firmware/build.md#hardware-qualification-2026-12-16)
verified all six colors and three full refresh/reset cycles with a fixed pattern.
The [general native backend](../firmware/build.md#native-ed2208-backend) now
supports application-supplied frames, all four rotations and cooperative long
BUSY waits. Framework/drawing adapters remain separate work; responsiveness
optimisation is deferred to `m5paco-b5l.27`.

Memory calculations, not measured allocations:

- Packed 4-bit full frame: `400 * 600 / 2 = 120000` bytes.
- RGB565 full frame: `480000` bytes.
- RGB888 full frame: `720000` bytes, excluding temporary buffers.

The vendor driver uses an RGB888 PSRAM framebuffer and converts to panel indices.
For a small MicroPython implementation, a packed frame or streamed rows may avoid
that cost. A generic 4-bit grayscale framebuffer still needs explicit palette
mapping: its numeric values are not automatically correct six-color indices.

Use full vendor-style refreshes initially. Fast/interrupted-refresh community
experiments are not a validated safe default and are not adopted here.

## Native API

Deploy [papercolor_display.py](../../romfs/lib/papercolor_display.py) through
ROMFS independently of the native firmware build. For example, display white:

```python
import asyncio
from papercolor_display import Display


async def main():
    display = Display()
    display.upload(b"\x11" * 120000)
    display.refresh_start()
    await display.wait()
    display.close()


asyncio.run(main())
```

Only one display may be open. `Display(power=None)` enables the PMIC display
rail and initializes the native panel; optionally inject an existing power
controller. `upload(buffer, rotation=0)` accepts a readable 120,000-byte
buffer, with the first pixel in the high nibble. Allowed colors are listed
above. Rotation 0/2 uses 400 x 600 logical row order; rotation 1/3 uses
600 x 400. The entire frame is checked before conversion; an invalid upload
does not replace a previously valid one. The source may be reused or freed
once upload returns; the backend retains a native RGB888 copy.

Each successful upload permits one `refresh_start()`. Poll `busy()` or
`await wait(timeout_ms=45000)` before `sleep()`, `wake()` or `close()`.
AUTO already sleeps the controller at refresh completion; `wake()` resets it
without changing the displayed image. `close()` is idempotent and restores
the original rail state, including leaving a previously enabled rail enabled.
Close before resetting the VM or transferring ownership to another application.

OSError/ETIMEDOUT is not permission to remove power: let physical BUSY finish
before retrying close. Close refuses an active panel and leaves the rail
enabled after a shutdown/transport failure. Allocation failure before panel
initialization restores the previous rail state. Other initialization errors
leave the rail enabled deliberately; investigate them rather than forcing
power off. Direct PMIC manipulation can bypass these lifecycle safeguards.

## Device acceptance points

Display all six native colors, verify orientation and nibble order, survive
repeated refresh/sleep/reset cycles, enforce a BUSY timeout, and test SD access
on the shared bus. Do not cut the display rail during an active refresh.
