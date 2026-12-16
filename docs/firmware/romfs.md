# ROMFS build and deployment

`mpremote` must be available directly on `PATH` for ROMFS build and deployment.
Install its ROMFS bytecode compiler extra with:

```sh
uv tool install mpremote --with mpy-cross
```

This remains a direct `mpremote` command; recipes do not use `uv run`, `uvx`,
or another fallback.

Build the ROMFS-enabled firmware:

```sh
just build
```

`just build` writes firmware to `build/M5STACK_PAPERCOLOR-romfs/`.
Put drivers in [romfs/lib/](../../romfs/lib/).

To replace ROMFS on a board already running compatible firmware:

```sh
just romfs /dev/serial/by-path/BOARD
```

Both ROMFS recipes require an explicit port; identify the board first rather
than selecting the first available USB serial device.
The recipe builds an image from [romfs/](../../romfs/) and deploys it directly,
replacing the partition; `mpremote` checks that the image fits. Soft-reset the
board afterwards to mount the new image. This does not reflash firmware.
`just romfs` compiles `.py` files when `mpy_cross` is available to `mpremote`;
use `just romfs-py PORT` to deploy source files without compilation.

The image includes [SOURCES.txt](../../romfs/SOURCES.txt): module origins,
pinned reference commits, copyright/license notices and qualification limits.
This is separate from native firmware provenance. Do not package host
`__pycache__` directories; run host checks with `PYTHONDONTWRITEBYTECODE=1`.

## Explicit whole-board example

The GUI-free [dashboard](../../romfs/dashboard.py) is unchanged.
[record_sample](../../romfs/record_sample.py) reuses its drawing and combines
real SHT40/RTC sampling, a panel refresh, mounted SD and IRQ-backed button B:

```python
import asyncio
import record_sample

asyncio.run(record_sample.main("/sd/readings.csv"))
```

Insert an owner-approved card first. The example never formats it. Press and
release **B** within 45 seconds: only that explicit action appends one CSV
record (ISO local RTC time, C, % RH) to the chosen path. Existing records are
preserved. The result is `(record, panel_was_busy_at_press)`. B remains polled
during refresh; no synthetic event is used. Missing hardware, file errors and
timeout propagate. Cancellation also closes the button and SD, then waits for
physical panel completion before closing it. The software-input-only hardware
exercise passed; physical B-during-refresh acceptance still requires an
available owner and is not inferred from that injected event.
No sleep/power removal, audible
output or microphone recording is started.

For the interactive qualification, press B while the panel is still BUSY:

```sh
just test-bundle PORT bundle-UNIQUE-RUN
just test-upstream PORT upstream-UNIQUE-RUN
```

Use fresh result names to preserve earlier logs/failures. The bundle fixture
refuses an existing dedicated test file, verifies its exact readback, then
removes only that file. It also opens/closes muted I2S output while display/SD
are active; it does not play or capture audio. Tests never build, deploy,
flash or erase as dependencies. Regression exclusions remain unchanged.
These recipes use `uv run --locked`; the qualification checkout currently
fails that prerequisite because its lockfile needs updating. See the
[test report](testing.md) for the recorded failures and direct existing-venv
runner verification; no dependency or lockfile update was performed here.

Older firmware has a frozen `papercolor` module, which takes precedence over the
ROMFS copy. To switch to the ROMFS version, rebuild and flash the firmware once
then deploy ROMFS. Later changes to
`papercolor` only require ROMFS deployment.

The `papercolor` module preserves the board constants and provides a lazy
shared `Board` integration:

```python
import papercolor

board = papercolor.Board()
sensor_i2c = board.i2c()
clock_i2c = board.i2c()  # same object, without bus reinitialization
```

`papercolor.i2c()` and `papercolor.spi()` use a module-level board instance.
The SPI object is the native `ed2208_native.SharedSD` transport, not a separate
`machine.SPI(1)` owner; firmware containing that module is required.
Pass existing bus or power objects to `Board(...)` when another owner controls
their lifecycle. An injected resource is reused but never released by
`board.close()`. Resources created by the board factories are deinitialized
by `close()`; module import creates no bus and changes no GPIO or power rail.
`power()` lazily creates the default M5PM1 on the shared internal I2C bus;
an injected power controller or factory can replace it.

The installed `mpy-cross` package lets `mpremote` compile `.py` drivers to
bytecode matching its MicroPython release. The pinned firmware build also
supplies `lib/micropython/mpy-cross/build/mpy-cross` for direct compatibility
checks. Any supplied `.mpy` must match the target firmware and architecture.
Record driver source and license information, and avoid names that duplicate
frozen modules.

The [partition table](../../boards/M5STACK_PAPERCOLOR/partitions.csv) reserves
3 MiB for the application, 1 MiB for ROMFS, and the remaining space from
`0x410000` for writable VFS, preserving the NVS and PHY offsets.
`just flash PORT` writes the firmware only; it does not erase the VFS or deploy
ROMFS.

**The firmware build does not flash or change the device.** This new VFS location is
incompatible with the previously flashed layout. Writing firmware alone does
not erase or initialize old filesystem data and can prevent USB from starting.
An erase destroys existing firmware, settings and files.

On the PaperColor, the firmware and image were flashed after a full backup and
erase. ROMFS mounted at `/rom`; source and pinned-compiler bytecode imported
across a soft reset, and a writable VFS file persisted. Replacing the ROMFS
image without reflashing the firmware also worked; the staged image was
restored afterwards. USB and the writable filesystem remained available when
the ROMFS header was erased or invalid, and the image was restored.
