
# M5Paper Color MicroPython drivers

Collect, develop, and test MicroPython drivers for the **M5Stack PaperColor,
SKU C151**, an ESP32-S3R8 board with a 4-inch Spectra 6 color e-paper display.

- [Official board documentation](https://docs.m5stack.com/en/core/PaperColor)
- [Product page](https://shop.m5stack.com/products/m5paper-color-esp32s3-dev-kit)
- [Research and documentation index](docs/README.md)
- [Upstream repositories and pinned revisions](upstream/README.md)

## Goal

Prefer drivers distributed as `.py` or `.mpy` files loaded from the filesystem
or ROMFS. Where necessary, consider loadable native `.mpy` modules or built-in
modules compiled into MicroPython firmware.

The workflow is to identify hardware, reuse existing MicroPython packages,
study C/C++ and ESP-IDF references, implement only the missing pieces, and test
on real hardware. Check [CheckMIM](https://checkmim.com/) before writing a driver.

## Device peripherals

| Peripheral | Research |
| --- | --- |
| ED2208-DOA / EL040EF1, 400 x 600 six-color e-paper | [Display](docs/peripherals/display.md) |
| M5PM1 power management, battery, switched rails | [Power](docs/peripherals/power.md) |
| SHT40 temperature and humidity | [Sensor](docs/peripherals/sht40.md) |
| RX8130CE real-time clock | [RTC](docs/peripherals/rtc.md) |
| ES8311 codec, ES7210 ADC, microphone, AW8737A amplifier | [Audio](docs/peripherals/audio.md) |
| microSD, two RGB LEDs, IR transmitter, buttons, Grove | [I/O and storage](docs/peripherals/io-and-storage.md) |

See the [hardware overview](docs/hardware/board.md),
[pin map](docs/hardware/pinout.md), and [datasheet catalog](docs/hardware/datasheets.md).

## Existing drivers and firmware

[The driver catalog](docs/software/drivers.md) separates vendor firmware,
filesystem-loadable Python candidates, C/C++ porting references, and unverified
alternatives. [The package scan](docs/research/packages.md) records CheckMIM
results, including archived packages and searches with no matches.

The research is source-verified. ROMFS board integration, A/B/C button events
and minimal M5PM1 control have focused hardware evidence; the remaining
peripherals are not yet integrated.

## Build custom firmware

An external PaperColor board definition builds against pinned upstream
MicroPython master, independently of UiFlow2:

```sh
git submodule update --init --depth 1 lib/micropython
make firmware
```

See the [firmware build guide](docs/firmware/build.md) for the container pin,
board settings, frozen Python/C-module extension points, and output files.
Building never flashes a board.

The [justfile](justfile) also provides `just build`, explicit-port flash/erase
recipes, and on-device tests:

```sh
just test-setup /dev/ttyACM0
just test /dev/ttyACM0
```

Confirm the port and close other serial monitors first. See the
[testing approach](docs/firmware/testing.md) for safety exclusions, test
dependencies, peripheral coverage, and verified results.

## Get the reference sources

After cloning this repository:

```sh
git submodule update --init --depth 1
```

This checks out the pinned top-level reference repositories from GitHub,
GitLab, and Codeberg. Nested firmware dependencies are intentionally not
initialized; see [upstream instructions](upstream/README.md) before building.