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
just romfs
```

By default, `mpremote` selects the first available USB serial port. To select a
specific board, use `just romfs /dev/ttyACM0` instead. Identify the board first.
The recipe builds an image from [romfs/](../../romfs/) and deploys it directly,
replacing the partition; `mpremote` checks that the image fits. Soft-reset the
board afterwards to mount the new image. This does not reflash firmware.
`just romfs` compiles `.py` files when `mpy_cross` is available to `mpremote`;
use `just romfs-py` to deploy source files without compilation.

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
A power controller is available only after injection or a `power_factory` is
provided.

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
