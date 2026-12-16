# PaperColor testing approach

## Scope and safety

Use two complementary layers:

1. **Upstream regression:** run the pinned MicroPython source's default stable
   suite on the physical board, with explicit exclusions for unsafe generic
   hardware wiring and flash/backup-memory mutation.

2. **Peripheral behavior:** obtain a valid sensor measurement and verify that
   an initialized external clock advances.

Keep project tests focused on useful outcomes. Leave generic runtime, memory,
and filesystem coverage to upstream. Firmware names, module placement, clock
settings, heap sizes, partition sizes, and chip revision inventories are
bring-up diagnostics, not ongoing project regression contracts.

Neither layer builds, flashes, erases, formats, enables peripheral power rails,
or installs a driver automatically. Tests interrupt the running application and
use soft resets. Close other serial monitors first. Select the confirmed board
explicitly; never use an automatic port or a wildcard.

The upstream suite uses RAM-backed filesystem fixtures, changes the ESP32's
internal RTC during its RTC test, and exercises the `mp-test`/`mp-test2` NVS
namespaces. Their namespace entries can remain after the tests. Do not treat
this as a zero-side-effect certification run on an application device.

The project provides ROMFS board integration, lazy shared resources, button
events and a minimal M5PM1 driver. It does not yet provide the remaining
peripheral drivers. The I2C tests are small protocol-level hardware checks;
passing them does not validate another candidate driver's API or behavior.

Host tests verify lazy bus creation, shared-object reuse, owned-only cleanup,
button events and PMIC register/error behavior with fake transports. They do
not access hardware.

## Prerequisites

- The [built/flashed baseline](build.md), presenting as
  `PaperColor (MicroPython)` over native USB.
- The [deployed ROMFS](romfs.md), containing the `papercolor` module.
- `just`, `uv`, Python 3.12 or newer, and `mpremote` on `PATH`. Run `uv sync`
  to prepare `.venv` with the remaining host tools.
- The pinned [MicroPython submodule](../../lib/micropython), including the
  `micropython-lib` dependency initialized by the firmware build.
- Exclusive access to the selected serial port.

`mpremote` must be directly available on `PATH`; recipes do not install it or
fall back to `uv run`, `uvx`, or another invocation.
Install it with ROMFS bytecode support using
`uv tool install mpremote --with mpy-cross`.

The verified host used CPython **3.14.4**, pyserial **3.5**, mpremote **1.29.0**,
and just **1.58.0**.

The upstream tests require `unittest` on the board. It was missing on the clean
baseline. Install it explicitly with `mpremote mip`:

```sh
mpremote connect list
just test-setup /dev/ttyACM0
```

`test-setup` downloads `unittest` from the default MicroPython package index and
installs it on the board. It does not change the firmware.

## Recipes

The repository [justfile](../../justfile) contains:

| Recipe | Effect |
| --- | --- |
| `just build` | Container build through the existing Makefile, four jobs |
| `just build 2` | The same build with two jobs |
| `just romfs [PORT]` | Build and deploy ROMFS from the staged files using mpremote |
| `just romfs-py [PORT]` | Build and deploy ROMFS without compiling Python files |
| `just flash PORT` | Verify and write firmware with the board in bootloader mode |
| `just erase-flash PORT` | **Destructive**, explicitly erase the selected board's entire flash |
| `just leave-bootloader PORT` | Supported watchdog reset out of ROM download mode |
| `just test-setup PORT` | Install the unittest package with mpremote mip |
| `just test-upstream PORT` | Upstream default stable suite with safety exclusions |
| `just test-board PORT` | Board-specific integration tests |
| `just test PORT` | Run both suites sequentially; stop on failure |

`PORT` is required except for `romfs` and `romfs-py`, which default to
`mpremote`'s automatic port selection. For this device the verified port was
`/dev/ttyACM0`; enumerate and identify it again after resets.
Use `just --dry-run flash PORT` to inspect commands without executing them.
Build and flash are never dependencies of a test recipe.

The recipes use `uv` and the project's `.venv`. For example:

```sh
just flash /dev/ttyACM0
```

This uses esptool rather than mpflash's unsupported external board-ID flashing
path. See the [build guide](build.md#first-flash-from-factory-firmware) for
bootloader entry and the [ROMFS layout notes](romfs.md) for partition details.
Do not run erase as a routine test remedy.

## Upstream regression coverage

```sh
just test-upstream /dev/ttyACM0
```

The recipe invokes the unmodified upstream `tests/run-tests.py`, detects
`esp32`/`xtensawin`, and selects its default stable directories: `basics`,
`micropython`, `misc`, `extmod`, `stress`, `thread`, `float`, `unicode`, and
`ports/esp32`, as supported by the detected build.

It uses one serial worker. Output is compared with CPython or upstream expected
output, or evaluated by the MicroPython `unittest` runner. Feature-based skips
remain visible; no failed test is converted to a skip.

Nine cases are explicitly excluded, separately from runtime skips:

| Cases | Reason |
| --- | --- |
| `extmod/machine_i2s_rate.py` | Generic ESP32 pins include GPIO19 (native USB) and GPIO21 (RGB), not PaperColor audio wiring |
| `extmod/machine_spi_rate.py` | Generic SPI defaults are not an isolated loopback fixture; the board shares display/SD SPI and intentionally disables SPI(2) defaults |
| `extmod/machine_uart_tx.py`, `machine_uart_irq_txidle.py` | Generic target wiring drives Grove pins without a confirmed fixture |
| `extmod/machine_pulse.py` | Physical pin driving without a board-specific fixture |
| `extmod/machine_mem_backup.py`, `machine_mem_backup_slice.py` | Writes retained backup memory without preserving application contents |
| `ports/esp32/esp32_rmt.py` | Requires a physical RMT loopback and drives generic Grove pins |
| `ports/esp32/partition_ota.py` | Rewrites boot files/partitions; the baseline is not an OTA layout |

Do not remove these exclusions merely to increase the pass count. Add a reviewed
PaperColor fixture/wiring definition and explicit opt-in where appropriate.

Host-only CLI/import/file tests, `extmod_hardware`, Internet tests, multi-board
tests, and performance benchmarks are not part of this default board run.
Network/radio functionality is not certified by these results.

## Board and peripheral checks

```sh
just test-board /dev/ttyACM0
```

These are also run by the upstream runner, using the same installed `unittest`.
Test scripts are executed from the host, not installed as application files.

| Test | Required observation and side effects |
| --- | --- |
| [SHT40 measurement](../../tests/board/test_i2c.py) | Obtain a non-heated high-precision measurement, validate response CRCs, and check operating temperature range |
| SHT4x driver | Public nonheated measurement and serial API; host fakes cover bad CRC, missing sensor and explicit heater gating; real-board reading returned 21.934 °C and 51.408% RH |
| [RX8130 progression](../../tests/board/test_i2c.py) | BCD seconds advance across a 1.2-second interval; valid-clock bring-up was approved and verified after preserving CHGEN and unrelated alarm/control state |
| A/B/C buttons | Interactive press, release, bounce filtering and 500 ms hold events; the host fake-pin suite covers state-machine edge cases without hardware access |
| RGB LEDs | GRB/800 kHz wrapper displays two bounded RGB tuples; visual check confirmed position 1 red, position 2 green, then clear and exact LDO restoration |
| M5PM1 status and RGB rail | Read identity/source/configuration, toggle the RGB LDO, verify the PMIC reports the requested state, and restore the exact original register |
| Grove no-power lifecycle | Lazy separate I2C(1) creation and owned-only cleanup completed without changing BOOST or disrupting the internal bus; fixture communication remains separate hardware acceptance |
| microSD lifecycle | Active-low card detect with card removed and reinserted; approved card mounted on the native shared transport, one dedicated test file was written/read/removed, and both mount and SD power/detect state were restored |

I2C checks deliberately use `I2C(0)`'s board defaults at 100 kHz rather than
supplying pins, so successful transactions also exercise the external board's
GPIO2/3 defaults. Protocol sources are linked in the
[SHT40](../peripherals/sht40.md) and [RTC](../peripherals/rtc.md) notes.

One-off firmware bring-up observations remain in the [build guide](build.md).
They do not need duplicate project tests. Destructive power-interruption testing
requires its own setup and approval.

### Coverage requiring drivers, fixtures, or manual checks

| Peripheral | Next meaningful test; not run automatically |
| --- | --- |
| Buttons A/B/C | Interactive press/release checks on GPIO10/9/1, active-low; reading an idle bit alone is not functional coverage |
| Spectra 6 display | Approved PMIC/EPD power sequencing, BUSY timeout, test pattern, visual color/orientation assessment and safe shutdown |
| ES8311/ES7210 audio | Approved codec power-up, identity/register checks, known capture signal, bounded-volume playback/loopback |
| microSD/display coexistence | Alternate SD and native display transfers after both clients are integrated; current microSD mount/file lifecycle does not claim display coexistence |
| IR transmitter | Receiver/photodiode fixture and protocol capture, not an unexplained GPIO pulse |
| Grove fixture | Approved 3.3 V-logic I2C accessory or loopback with documented address; verify a transaction and exact BOOST restoration before claiming port operation |
| M5PM1 peripheral loads | Verify display, SD and Grove availability while each downstream driver controls its load; current PMIC register coverage does not claim those peripherals work |
| RTC alarms/IRQ and PMIC sleep/wake | Explicit time/wake setup, flags, timing and power/USB observations; never silently change charging or shutdown settings |

When a driver is integrated, add focused driver-level tests for its actual
methods using fake transports (CRC failures, NACK/timeouts, boundary values,
state preservation), then hardware integration checks. Do not mistake the
raw-protocol smoke tests above for those future driver tests.

## Results and failure handling

Generated logs, upstream JSON reports, and failed-test `.exp`/`.out` files live
under ignored `build/test-results/upstream` and `build/test-results/board`.
Recipes retain nonzero exit status through `tee`. Inspect a failed run with:

```sh
python3 lib/micropython/tests/run-tests.py \
    --result-dir build/test-results/board --print-failures
```

Substitute `upstream` for the upstream result directory. Preserve the first
failure before rerunning; do not broaden skip patterns or reflash to hide it.
Keep the firmware hash, MicroPython commit, host/tool versions, exact filters,
result counts, runtime skips, and hardware setup with each validation record.
Avoid concurrent runs, serial monitors, or peripheral scripts on the same board.

### Verified baseline: 2026-12-15

Firmware: MicroPython **1.30.0-preview**, source
`52a96d352d6e8ff8a50bca72203e54b404bf6bbe`, board `M5STACK_PAPERCOLOR`.
Merged BIN SHA-256:
`bd2f1dcf19dbc59a88174debb850bafd56c3dd1264cfc33007066e5ab83834d6`.

| Layer | Result |
| --- | --- |
| Upstream stable suite with the exclusions above | **974 passed, 0 failed, 86 skipped**; 27,052 individual testcases |
| Functional peripheral suite | **1 passed, 0 failed, 1 skipped**, in one script |
| Missing coverage exposed | RX8130 voltage-loss flag set: clock progression was skipped rather than initializing the clock implicitly |

The sensor measurement passed its integrity/range checks; this is not a
calibrated accuracy measurement. No RTC configuration was changed.
Clock-validity bring-up and progression coverage are tracked in Beads
`m5paco-41o` (P3).

The 86 upstream runtime skips include unsupported optional features, different
float precision, host-only file access, and absent example C modules. Their
complete names and any runner-supplied reasons remain in the upstream
console/JSON report. They are
distinct from the nine deliberately filtered hardware/OTA tests above.
