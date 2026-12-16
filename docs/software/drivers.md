# Driver and firmware catalog

Research date: **2026-12-15**. The candidate tables below remain source research,
not blanket compatibility claims. Subsequent board-qualified standalone
drivers and thin integration are packaged in [ROMFS](../../romfs/), with
[source/license notices](../../romfs/SOURCES.txt). Actual per-feature results,
prerequisites and failures are authoritative in the
[hardware matrix](../firmware/testing.md).

The baseline provides SHT40, RX8130CE, M5PM1, buttons, RGB, native framebuffer
integration, shared-SPI SD, explicit speaker/microphone streams, Grove access
and peripheral-aware sleep preparation. This does not certify every register
or optional method. Grove qualification is specifically the owner-confirmed
5 V-input BMP180 setup, not an arbitrary 3.3 V sensor/supply. IR and optional
nano-gui/LVGL profiles are excluded from baseline qualification.

## Preferred sources by peripheral

| Area | Existing Python / MicroPython route | Exact-chip or board C/C++ reference | Initial approach |
| --- | --- | --- | --- |
| Power | UiFlow2 `driver/m5pm1.py` | M5PM1 and M5Unified | Evaluate extraction of Python driver first |
| Display | GUI-free `framebuf`, optional nano-gui then LVGL; UiFlow2 `M5.Lcd` is firmware-specific | M5GFX `Panel_ED2208` | Qualify a native C/C++ binding; keep protocol and conversion native |
| SHT40 | UiFlow2 `driver/sht4x.py`; GitLab/Codeberg alternatives | Sensirion `embedded-i2c-sht4x` | Reuse low-level Python, validate dependencies and CRC |
| RX8130CE | Codeberg `rx8130ce-micropython` | M5Unified `RX8130_Class` | Inspect import/API caveats, then test on board |
| ES8311 playback | Third-party Python candidate; UiFlow2 native services | M5Unified PaperColor speaker callback | Adapt board power/pins/clocking before importing |
| ES7210 capture | PyDevices exact-chip candidate; native `machine.I2S` RX | M5Unified PaperColor mic callback | [Explicit board capture](../peripherals/audio.md#qualified-explicit-microphone-capture), retaining exact PaperColor routing |
| SD | `sdcard` package or suitable firmware `machine.SDCard` | Factory demo / M5Unified SPI map | Coordinate shared SPI and PMIC power |
| RGB | Built-in / `micropython-lib` `neopixel` | Vendor GRB example | Enable supply, use GPIO21 |
| IR TX | `micropython_ir/ir_tx` | UiFlow2 native `rmt_ir` | Use GPIO48 and validate RMT support |
| Buttons | `machine.Pin` | M5Unified button implementation | Small debounced board wrapper |
| Grove / USB / Wi-Fi | Firmware I2C, USB, network APIs | ESP-IDF / vendor board config | No new onboard chip driver required |

Detailed links and limitations are in the [peripheral notes](../README.md).

## Included repositories

| Repository | Kind | Why included |
| --- | --- | --- |
| [m5stack/M5GFX](https://github.com/m5stack/M5GFX) | C++ | Exact ED2208 panel and board wiring |
| [m5stack/M5Unified](https://github.com/m5stack/M5Unified) | C++ | Board audio, RTC, power and buttons |
| [m5stack/M5PM1](https://github.com/m5stack/M5PM1) | C++ | Official power-controller register driver |
| [m5stack/M5PaperColor-UserDemo](https://github.com/m5stack/M5PaperColor-UserDemo) | ESP-IDF application | Official complete-board integration |
| [m5stack/uiflow-micropython](https://github.com/m5stack/uiflow-micropython) | MicroPython fork / firmware | Existing board config, native bindings, Python drivers |
| [Sensirion/embedded-i2c-sht4x](https://github.com/Sensirion/embedded-i2c-sht4x) | Manufacturer C | SHT4x protocol authority |
| [micropython/micropython-lib](https://github.com/micropython/micropython-lib) | Python packages | SD and NeoPixel references |
| [peterhinch/micropython_ir](https://github.com/peterhinch/micropython_ir) | Python | ESP32 IR transmitter |
| [jposada202020/MicroPython_SHT4X](https://github.com/jposada202020/MicroPython_SHT4X) | Python, archived | CheckMIM-discovered historical package |
| [raptor09010/Micropython-ES8311-Library](https://github.com/raptor09010/Micropython-ES8311-Library) | Python candidate | ES8311 playback; incompatible default pin side effects |
| [easytarget/rx8130ce-micropython](https://codeberg.org/easytarget/rx8130ce-micropython) | Codeberg Python | Exact RTC chip |
| [thiesw/sht3x4x](https://gitlab.com/thiesw/sht3x4x) | GitLab Python | SHT4x alternative, license qualification |
| [PFalko/m5stack-papercolor-esphome](https://github.com/PFalko/m5stack-papercolor-esphome) | ESPHome / C++ | Independent PMIC, full-refresh and shutdown integration |
| [derek-group4474749/m5papercolor](https://gitlab.com/derek-group4474749/m5papercolor) | Arduino application | Exact-board application despite template README; no explicit license found |

Paths, license qualifications, and exact commits are maintained in the
[submodule manifest](../../upstream/README.md).

## Packaging implications

1. **Filesystem `.py`:** preferred first step for I2C register drivers and thin
   optional GUI adapters, not the ED2208 protocol implementation.
2. **Bytecode `.mpy`:** compile for the target MicroPython bytecode version;
   this is not automatically portable across all firmware releases.
3. **ROMFS / frozen Python:** deployment options for Python modules, subject
   to firmware support. They do not make a firmware-specific native service
   available on generic firmware.
4. **Loadable native `.mpy`:** useful for a bounded algorithm, such as pixel
   conversion. It cannot simply link an arbitrary Arduino/ESP-IDF driver and
   call any firmware symbol. The dynamic runtime has explicit limitations.
5. **Built-in external C/C++ module:** appropriate when DMA, RTOS integration,
   or vendor libraries require services not exported to dynamic native modules.
   This is the planned display-backend route. LVGL additionally requires an
   opt-in native binding build; nano-gui can use ROMFS after backend installation.

See the [optional display-framework research and design](display-frameworks.md)
for source evidence, memory trade-offs and the native/framebuffer/nano-gui/LVGL
delivery gates, with micro-gui as a secondary option and u8g2 conditional on RAM.

References: [MicroPython packages](https://docs.micropython.org/en/latest/reference/packages.html),
[`.mpy` compatibility](https://docs.micropython.org/en/latest/reference/mpyfiles.html),
[native `.mpy` modules](https://docs.micropython.org/en/latest/develop/natmod.html),
[external C modules](https://docs.micropython.org/en/latest/develop/cmodules.html),
and [filesystems](https://docs.micropython.org/en/latest/reference/filesystem.html).
Development-branch documentation must be checked against the selected release.

## Suggested implementation order

Start with non-destructive identification and M5PM1 rail control, then SHT40
and RTC reads, basic display colors, buttons/RGB/SD/IR, and finally audio.
This is a technical dependency order, not a list of claimed or scheduled tasks.
Track substantial implementation work in Beads when it begins.
