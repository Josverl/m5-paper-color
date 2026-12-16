# PaperColor testing approach

## Scope and safety

Use two complementary layers:

1. **Upstream regression:** run the pinned MicroPython source's default stable
   suite on the physical board, with explicit exclusions for unsafe generic
   hardware wiring and flash/backup-memory mutation.

2. **Peripheral behavior:** exercise the implemented drivers and shared
   resources, with actual measurements/user observations and explicit
   prerequisites; see the per-feature matrix below.

Keep project tests focused on useful outcomes. Leave generic runtime, memory,
and filesystem coverage to upstream. Firmware names, module placement, clock
settings, heap sizes, partition sizes, and chip revision inventories are
bring-up diagnostics, not ongoing project regression contracts.

No test recipe builds, flashes, erases, formats or deploys as a dependency.
Peripheral fixtures exercise only their explicitly approved loads and rails.
Tests interrupt the running application and
use soft resets. Close other serial monitors first. Select the confirmed board
explicitly; never use an automatic port or a wildcard.

The upstream suite uses RAM-backed filesystem fixtures, changes the ESP32's
internal RTC during its RTC test, and exercises the `mp-test`/`mp-test2` NVS
namespaces. Their namespace entries can remain after the tests. Do not treat
this as a zero-side-effect certification run on an application device.

The [baseline ROMFS](romfs.md) now packages standalone drivers, lazy board
integration, GUI-free examples and [source/license notices](../../romfs/SOURCES.txt).
Qualification is feature-specific: an I2C response alone does not establish
measurements, audio quality or arbitrary methods. Whole-board physical-button
timing remains pending where explicitly identified below.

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
| `just romfs PORT` | Build and deploy ROMFS to an explicitly selected board using mpremote |
| `just romfs-py PORT` | Build and deploy source ROMFS to an explicitly selected board |
| `just flash PORT` | Verify and write firmware with the board in bootloader mode |
| `just erase-flash PORT` | **Destructive**, explicitly erase the selected board's entire flash |
| `just leave-bootloader PORT` | Supported watchdog reset out of ROM download mode |
| `just test-setup PORT` | Install the unittest package with mpremote mip |
| `just test-upstream PORT [RUN]` | Upstream default stable suite with safety exclusions; use a fresh RUN to retain results |
| `just test-bundle PORT RUN` | Explicit SD/display/muted-audio integration; physical B press during refresh required |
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
| [Peripheral-aware ESP sleep/wake](../../tests/sleep_wake.py) | Timed, RX8130 IRQ/PYG2 and physical B wake resumed ROMFS application code; actual SD/panel cleanup, failed-unmount recovery and interrupted RTC setup restoration passed; final 2-second steady-green indication visually confirmed |
| Grove no-power lifecycle | Lazy separate I2C(1) creation and owned-only cleanup completed without changing BOOST or disrupting the internal bus; fixture communication remains separate hardware acceptance |
| [Baseline bundle / SD sample example](../../romfs/record_sample.py) | Successive ROMFS replacement and real sensor/RTC/display/SD/muted-I2S cleanup passed with explicitly injected software input; **physical B during refresh remains unverified**, so `.17` remains open |
| [Grove BMP180](../../tests/grove.py) | Approved 5 V-input breakout: address `0x77`, ID `0x55`, compensated 21.5 C / 100833 Pa; internal SHT40/RTC usable afterwards, owned bus closed and full PMIC config restored to `0x17` / BOOST off |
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
| Other Grove fixtures | BMP180 breakout qualified below; APDS-9960 / 3.3 V-only accessory operation and multimeter supply-voltage qualification remain unverified |
| M5PM1 peripheral loads | Verify display, SD and Grove availability while each downstream driver controls its load; current PMIC register coverage does not claim those peripherals work |
| PMIC power removal and sleep current | Not covered by approved ESP deep-sleep tests; require separate power-removal approval and current measurements; never silently change charging or shutdown settings |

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

### Production display backend qualification, 2026-12-16

Task: `m5paco-b5l.11`. Target: PaperColor serial `441bf6c1333c0000`,
physical USB path `pci-0000:00:14.0-usb-0:2:1.0`. The other attached board is
not part of this test. Source: MicroPython
`52a96d352d6e8ff8a50bca72203e54b404bf6bbe`, project base `ecb70e3`
plus the restored native backend changes.

| Check | Current result |
| --- | --- |
| Host display lifecycle regression | 8 passed after fixes; focused Ruff formatting/lint and ty passed |
| Native firmware build | Passed with pinned IDF 5.5.6; merged SHA-256 `f2c9e1d8f99abd92fe3f14ff5a770c45982e5eb2a00d7cec0399b46817c592e6` |
| On-device backend tests | Runs 2 and 3: 2 unittest cases passed each, 0 failed/skipped; four refresh/rotation cycles and native allocation recovery |
| Visual palette/rotation | Human confirmed final rotation: green/blue/red/yellow/white/black top-to-bottom, blue above red marker at lower left |
| Native software faults | Fault run 3: 3 unittest cases passed, 0 failed/skipped |
| SD/display coexistence | Separate task `m5paco-b5l.26`; not tested here |

#### Historical host failures (before lifecycle fixes)

Command:

```sh
python3 -m unittest discover -s tests/host -p 'test_papercolor_display.py' -v
```

Expected: all eight tests pass. Actual: six passed and two failed, exit 1.
Allocation failure left the newly enabled rail on; a failed rail restoration
left an old Python owner able to close a subsequently opened native display.
The failing assertions and tracebacks were:

```text
FAIL: test_allocation_failure_restores_rail
Traceback (most recent call last):
  File "tests/host/test_papercolor_display.py", line 98, in test_allocation_failure_restores_rail
    self.assertFalse(self.power.enabled)
AssertionError: True is not false

FAIL: test_failed_rail_restore_cannot_close_a_subsequent_owner
Traceback (most recent call last):
  File "tests/host/test_papercolor_display.py", line 114, in test_failed_rail_restore_cannot_close_a_subsequent_owner
    self.assertTrue(self.native.open)
AssertionError: False is not true
```

These are fake-transport host failures, not on-device observations.

The first validation rerun stopped at `ruff check` before tests or typing:
`SIM117` on the new nested context managers at line 109. `ruff check --fix`
also exited 1 without changing that diagnostic (no automatic fix was available).
It was combined manually before rerunning validation; neither invocation
counts as a test pass.

Build command: `python3 scripts/build_firmware.py 4`, log
`build/ed2208-backend-build.log`. Merged image: 1,878,224 bytes;
application: 1,812,688 bytes; application headroom: 1,333,040 bytes.

#### Installed mpflash custom-board lookup failure

Command:

```sh
mpflash --dir build/ed2208-backend-firmware --no-interactive flash \
  --serial /dev/ttyACM0 --board M5STACK_PAPERCOLOR --port esp32 \
  --version 1.30.0-preview --custom --method esptool \
  --no-erase --no-format --no-retry
```

Installed mpflash `1.29.1b1` exited 1 **before writing**. Expected one custom
board flashed; actual output (no traceback):

```text
Board M5STACK_PAPERCOLOR not found in board database
Board M5STACK_PAPERCOLOR not found
Firmware not found for M5STACK_PAPERCOLOR on /dev/ttyACM0, skipping
No boards were flashed
```

Log: `build/ed2208-backend-flash.log`. The dedicated cache contains exactly one
registered image and its SHA-256 equals the build. Use the already established
`just flash PORT` esptool recipe instead; this does not change board selection,
image, partition layout, or erase/format authorization.

The redirected `just flash /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0`
attempt exited 120 with an empty `build/ed2208-backend-esptool.log`; no write
was established. `just --version` and `just --dry-run flash PORT` subsequently
worked. The cause of the launcher failure is not established.

Executing that recipe's exact checksum and esptool commands directly succeeded:

```sh
(cd build/M5STACK_PAPERCOLOR-romfs && sha256sum --check SHA256SUMS)
esptool --chip esp32s3 \
  --port /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --after watchdog-reset write-flash --flash-mode keep \
  --flash-size keep --flash-freq keep 0x0 \
  build/M5STACK_PAPERCOLOR-romfs/firmware.bin
```

Esptool 5.7.0 wrote 1,878,224 bytes, verified the flash hash, and watchdog-reset
the target. Log: `build/ed2208-backend-direct-esptool.log`. The returning USB
serial and MicroPython `_build='M5STACK_PAPERCOLOR'` match. ROMFS and the
installed `unittest` remain readable; ROMFS0 is 1,048,576 bytes. The general
native API imports and reports no open owner. This is flashing/import evidence,
not yet a display test pass.

#### Device run 1: test incompatibility (historical failure)

The 50,920-byte source-only ROMFS bundle was deployed independently, and
`papercolor_display.__file__` verified as `/rom/lib/papercolor_display.py`.
The source directory's host-generated `__pycache__` was removed before building
the deployed image.

From `lib/micropython/tests`:

```sh
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 --result-dir /home/jos/mypython/m5-paper-color/build/test-results/ed2208-backend-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/ed2208_backend.py
```

Expected: two unittest cases pass, covering four rotations and a real native
allocation failure. Actual: zero cases passed, two errors, exit 1. Rotations
0 and 1 completed (15,066/14,962 ms); rotation 2 reached an unsupported
negative-step tuple slice. That test error left the native owner open, so the
allocation test then correctly raised EBUSY rather than allocating another
panel. No timeout or rail cut occurred.

The complete failure output, expected output and diff are preserved under
`build/test-results/ed2208-backend-20261216-run1/`; the tracebacks were:

```text
FAIL: test_cycles <class 'BackendTests'>
Traceback (most recent call last):
  File "/lib/unittest.py", line 358, in run_one
  File "<stdin>", line 129, in test_cycles
  File "asyncio/core.py", line 1, in run
  File "asyncio/core.py", line 1, in run_until_complete
  File "asyncio/core.py", line 1, in run_until_complete
  File "<stdin>", line 67, in exercise
  File "<stdin>", line 39, in pattern
NotImplementedError: only slices with step=1 (aka None) are supported

FAIL: test_native_allocation_failure <class 'BackendTests'>
Traceback (most recent call last):
  File "/lib/unittest.py", line 358, in run_one
  File "<stdin>", line 142, in test_native_allocation_failure
OSError: [Errno 16] EBUSY
```

The test now uses an explicit reverse palette and closes an idle panel on
unexpected test errors. It never removes power or closes a panel still BUSY.
The rerun also records an independent asyncio heartbeat during `Display.wait()`.

#### Device run 2: backend pass

Same command, firmware and ROMFS as run 1, with result directory
`build/test-results/ed2208-backend-20261216-run2` and the corrected host test.
The runner and `_results.json` report one passing script, two passing unittest
cases, zero failures, no skips. All four rotations refreshed successfully.
Initialization: 58 ms; upload: 107-127 ms; refresh-start: 365 ms;
completion (including refresh-start): 14,946-15,072 ms; sleep: 0 ms;
wake/reset: 31 ms; close: 6 ms. Independent asyncio heartbeat counts were
1,458-1,470 per refresh, with measured maximum gaps of 10-13 ms.

The test rejects invalid lengths, rotations and palette nibbles before upload,
mutates/deletes the caller's source before refreshing, refuses close/sleep/wake/
upload/restart during actual BUSY, verifies deadline errors retain rail and
owner, and recovers after exhausting memory enough to fail native framebuffer
allocation. Native reinitialization after that allocation failure also passed.
The user confirmed the final rotation's expected palette and marker positions.

The log records GC/native/PSRAM/DMA samples. Because the previous failed run's
memory-pressure test already lowered the boot-wide allocator minima, those
run-2 minima are **not isolated peak measurements**.

#### Native fault-injection method

The [fault cases](../../tests/ed2208_faults.py) require runner `--via-mpy --begin`
prologue setting `sys.modules["_ed2208_fault_addresses"]` to the exact flashed ELF's
`display_bus.error` and `refresh_started` addresses. Never reuse addresses
after rebuilding without resolving them again and verifying the flashed image.
This tests real native branches without shipping a fault-injection API.
It writes only those two RAM state variables, never peripheral registers or
the physical BUSY signal. It does not simulate an electrical SPI fault.

For merged SHA-256
`f2c9e1d8f99abd92fe3f14ff5a770c45982e5eb2a00d7cec0399b46817c592e6`,
the pinned IDF container's `xtensa-esp32s3-elf-gdb --batch
build/M5STACK_PAPERCOLOR-romfs/micropython.elf` resolved:

```text
p/x &'(anonymous namespace)::display_bus'.error  -> 0x3fca49bc
p/x &'(anonymous namespace)::refresh_started'    -> 0x3fca49a8
p sizeof('(anonymous namespace)::refresh_started') -> 8
```

The first offline GDB attempt used an incorrectly escaped quote and failed
parsing before device access; the corrected expressions above succeeded.
The image-specific prologue was temporarily stored at
`build/ed2208-fault-addresses.py`; its contents are recorded below.
Transport errors are injected only while idle. The refresh-deadline case uses
an actual refresh and temporarily expires its timestamp, verifies ETIMEDOUT
and EBUSY/power retention, restores the timestamp, and cooperatively waits
for real completion.

The initial invocation was interrupted before launch: no result directory,
log or active process existed afterward. After renewed user permission, the
running application was hashed directly through `esp32.Partition.RUNNING`;
its SHA-256 matched the exact built application:
`305a9c1c451ea45bc3c9d2a901f3fc941d57bbd3a68079e9fc2379b213546dc9`.
No reflash was necessary. The independent host display/PMIC/SD run passed
26 tests (`PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=tests/host python3 -m unittest
test_papercolor_display test_m5pm1 test_papercolor_sd -v`).

#### Fault run 1: missing injected fixture (historical failure)

The backend-runner command above was used with `--begin
/home/jos/mypython/m5-paper-color/build/ed2208-fault-addresses.py`, test
`tests/ed2208_faults.py`, and result directory
`build/test-results/ed2208-faults-20261216-run1`. Expected: three fault cases
pass. Actual: exit 1 before any fault injection; this checkout only executes
the `--begin` prologue in `--via-mpy` mode. The test attempted to skip from
`setUp`, which this installed MicroPython unittest did not catch:

```text
Traceback (most recent call last):
  File "<stdin>", line 75, in <module>
  File "/lib/unittest.py", line 421, in main
  File "/lib/unittest.py", line 236, in run
  File "/lib/unittest.py", line 221, in run
  File "/lib/unittest.py", line 389, in _run_suite
  File "/lib/unittest.py", line 351, in run_one
  File "<stdin>", line 20, in setUp
  File "/lib/unittest.py", line 78, in skipTest
SkipTest: requires exact flashed ELF addresses via runner --begin
```

Full expected/actual output and runner comparison remain in that run directory.
The corrected invocation adds `--via-mpy`. Missing fixtures now produce the
upstream-supported whole-script `SKIP`, not a misleading unittest error.

Fault run 2 added `--via-mpy` and used result directory
`build/test-results/ed2208-faults-20261216-run2`, but failed before test execution:

```text
Traceback (most recent call last):
  File "<stdin>", line 40, in <module>
AttributeError: 'module' object has no attribute '_ed2208_fault_addresses'
```

The prologue attempted to add an attribute to MicroPython's fixed `sys` module.
The fixture now uses the writable `sys.modules` mapping instead. No RAM fault
state was changed in either failed invocation.

#### Fault run 3: pass

The same runner command used `--via-mpy --begin
/home/jos/mypython/m5-paper-color/build/ed2208-fault-addresses.py` with result
directory `build/test-results/ed2208-faults-20261216-run3`.
One script passed, three unittest cases passed, zero failures or skips.
Both native error codes propagated while retaining the rail, and close
recovered from a latched transport error. Expiring the native refresh timestamp
during actual BUSY raised ETIMEDOUT; close still raised EBUSY, the timestamp
was restored, and cooperative waiting completed the physical refresh.

For this exact image only, the prologue contents were:

```python
import sys
sys.modules["_ed2208_fault_addresses"] = (0x3FCA49BC, 0x3FCA49A8)
```

Re-resolve the ELF symbols and compare the running application hash before
reusing this method. These are native software-state tests, not electrical
SPI/BUSY fault injection.

#### Device run 3: clean-boot measurements

After confirming no native owner and resetting only the selected board,
the backend run command was repeated with result directory
`build/test-results/ed2208-backend-20261216-run3`.
One script/two unittest cases passed, zero failures or skips. All four
refresh/sleep/wake-reset cycles passed again. Init: 59 ms; upload: 107-128 ms;
refresh-start: 365 ms; completion: 14,946-15,066 ms; sleep: 0 ms;
wake/reset: 31 ms; close: 6 ms. Independent heartbeat maximum gap: 16 ms.

PSRAM free before/after init: 8,319,968/7,598,792 bytes; test-inclusive
low-water: 6,896,316 bytes. Main internal DMA heap free before/after init:
201,896/198,124 bytes; low-water: 198,124 bytes. GC allocation samples:
29,024-392,976 bytes. Test patterns and instrumentation are included.
The native allocation-exhaustion case ran afterward, so it did not contaminate
these recorded pre-exhaustion minima.

All board test invocations were sequential on this one board; no multi-tests
were run, and the other attached device was not opened or flashed.

Final focused Ruff formatting/lint and ty checks passed. The project-wide ty
run from the preceding worktree audit still has four pre-existing diagnostics
in unchanged `papercolor_rgb.py`; this task does not claim a clean full-project
typing baseline.

### Packed framebuffer bridge qualification, 2026-12-16

Task `m5paco-b5l.24`; same PaperColor physical path/serial and native firmware
as the backend qualification above. This is a ROMFS-only addition; no firmware
rebuild/flash or partition change is required. The earlier 100 ms heartbeat
target remains deferred to `.27`, following the user's existing decision.

| Check | Result |
| --- | --- |
| Native GS4 nibble mapping | Source inspection and device probe agree: pixels 3/5/6 produce bytes `35 60` |
| Host display/framebuffer lifecycle | 13 tests passed (8 existing display, 5 new commit/coalescing/cancellation/error cases) |
| Focused Ruff formatting/lint | Passed |
| Focused ty | Passed with `--extra-search-path romfs/lib` |
| On-device dashboard/coalescing/60-second unchanged gate | Passed: one unittest case, no failures or skips |
| Visual dashboard | User confirmed text, layout/orientation and all six colors |

Two preliminary `mpremote ... exec` packing probes failed before execution:

```text
mpremote: failed to access /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0
(it may be in use by another program)
```

`fuser -v /dev/ttyACM0` identified Edge PID 156872 as the owner. The first
user-reported disconnect did not release its handle; after the user closed
the tab/browser, the probe succeeded. No process was terminated, device
flashed, or peripheral changed by either failed connection. The returning
native module reported an existing display owner from browser use. Native
`close()` safely released it before deployment; `is_open()` then returned false.

Initial `ty check romfs/lib/papercolor_framebuf.py romfs/dashboard.py`
reported four `import-not-found` diagnostics: `papercolor`,
`papercolor_framebuf`, `rx8130`, `sht4x`. Adding the actual ROMFS library
search path resolved all four; no dependency or project-wide configuration
change was needed:

```sh
ty check --extra-search-path romfs/lib romfs/lib/papercolor_framebuf.py romfs/dashboard.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/host -p 'test_papercolor_display.py' -v
```

#### ROMFS deployment and device run 1

Deployed `build/framebuffer-bridge.romfs`, **55,342 bytes**, to the already
qualified 1,048,576-byte ROMFS0 partition using:

```sh
mpremote romfs --no-mpy --output build/framebuffer-bridge.romfs build romfs
mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume romfs --partition 0 deploy build/framebuffer-bridge.romfs
mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 reset
```

The image listing contained only the intended README and Python sources, no
host caches. The native firmware/application hashes remain those recorded
above; no firmware rebuild, flash or partition change was performed.

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/framebuffer-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/framebuffer_bridge.py
```

Exit 0; one script/one unittest case passed, zero failures, skips or ignored
tests. Console log and `_results.json` are in that isolated result directory.
The test read the real SHT40 and valid RX8130 without changing RTC time.
Native framebuffer clipping, odd rectangles, clipped mono/palette blit and
`0x35` red/blue nibble packing passed. Upload hashes were exactly FIRST then
LATEST: SUPERSEDED was never uploaded. **60,060 ms** of repeated unchanged
commits left the count at two. Invalid palette index 4 raised without another
refresh. A third physical refresh exercised cancellation and BUSY-safe close:
the rail remained on, close raised EBUSY, and a resumed wait completed safely.
No `lvgl`, `gui` or `u8g2` module was loaded.

End-to-end 5 ms heartbeat maximum gap: **870 ms**, including synchronous
initialization, composition, commit/refresh start and test instrumentation.
This is not a phase-isolated latency measurement or a sub-100-ms claim;
the existing user decision leaves application-driven profiling to `.27`.

| Memory sample | GC allocated/free bytes | PSRAM free bytes | Main internal DMA heap free bytes |
| --- | --- | --- | --- |
| Before | 36,832 / 8,284,192 | 8,320,372 | 202,908 |
| First active commit | 282,832 / 7,293,104 | 7,281,344 | 197,884 |
| Active and latest pending | 523,344 / 7,026,352 | 6,896,316 | 197,884 |
| Completed | 523,824 / 6,842,384 | 7,088,832 | 197,884 |
| Closed, after collection | 283,696 / 7,082,512 | 7,809,732 | 200,460 |

PSRAM allocator low-water: 6,896,316 bytes, largest sampled free block at peak
6,815,744 bytes; main DMA low-water: 197,736 bytes. These include the test
runner, hashes, obsolete snapshots awaiting GC and JSON/heartbeat instrumentation;
GC columns are samples, not an instrumented absolute high-water. Closed GC
still includes the live test's Canvas/staging/last-submitted snapshot; it is
not evidence of a backend leak. Native retained image/table remain
720,000/2,400 bytes plus the existing static 200-byte transfer row.

The user confirmed the final landscape dashboard text, layout and six colors.
A final device probe verified imports from `/rom/lib/papercolor_framebuf.py`
and `/rom/dashboard.py`, and `ed2208_native.is_open()` was false. Serial was
released. Only this PaperColor was accessed; no multi-tests were run.
Focused Ruff formatting/lint, scoped ty and all 13 host display/canvas tests
passed again.

### Shared display/SD hardware qualification, 2026-12-16

Task `m5paco-b5l.26`; same identified PaperColor, native firmware hashes and
55,342-byte ROMFS as the framebuffer qualification above. No firmware or ROMFS
write was needed. Existing approval recorded in `.10` permits new SD test files
and their removal, never removal of pre-existing content.

| Board/check | Result |
| --- | --- |
| PaperColor native display and SD on SPI2 | Passed, one script/one unittest case |
| SD file write/sync/read during physical panel BUSY | Passed at 100 kHz, 400 kHz and 1.32 MHz |
| Display CS inactive during SD transfers | Passed, 1,781 checked native SD calls |
| Initialization/error/client cleanup isolation | Passed |
| SD directory and original PMIC state restored | Passed |
| Additional visual inspection of final display | Not performed: user unavailable |

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/shared-spi-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/shared_spi.py
```

Exit 0; one case passed, zero failures, skips or ignored tests. Console and
`_results.json` agree in the isolated result directory. Each 4,096-byte
write/sync/read compared the entire distinct payload, with physical display
BUSY asserted both before and after the roundtrip:

| SD baud | Roundtrip ms |
| --- | ---: |
| 100,000 | 1,394 |
| 400,000 | 407 |
| 1,320,000 | 178 |

Both real client initialization orders passed. An injected card-factory EIO
after native SD initialization removed only the SD handle, restored detect/SD
power and left the refreshing display/rail intact. This is a software lifecycle
fault, not an electrical SPI fault. BUSY display close, invalid SD SPI mode,
mismatched transfer buffers and use of the deinitialized SD transport raised
explicitly without invalidating the other client. The display was closed and
reopened while SD remained mounted/readable. SD was subsequently unmounted and
closed during the second display waveform; the display completed safely.

The test refused to overwrite an existing
`/sd/.papercolor-coexist-eb73e2d.bin`. It created only that new file, removed it,
synced, and verified the original directory entry set. It did not format,
erase or read/modify unrelated file contents. Final assertions verified both
clients closed and original display power plus masked SD GPIO mode/output/pull
state restored; serial was released. No other board or multi-test was used.

These are functional coexistence and software-observed CS checks, not a
logic-analyzer clock/CS capture or display readback. The additional requested
visual check of "SHARED SPI: PASS" and six bands could not be obtained because
the user was unavailable; it is not counted as passed. The earlier `.24`
visual confirmation remains separate evidence.

Focused Ruff formatting/lint and seven existing SD lifecycle host tests passed.
An initial ty invocation could not resolve `unittest` in the MicroPython stub
set; using the existing upstream library as an additional search path passed:

```sh
ty check --extra-search-path romfs/lib \
  --extra-search-path upstream/micropython/micropython-lib/python-stdlib/unittest \
  tests/shared_spi.py
```

### Optional nano-gui qualification, 2026-12-16

Task `m5paco-b5l.20`; nano-gui pinned as a submodule at
`7de5e22a54ad8790f35eb62206920ba62556f395`. Same PaperColor and native
firmware as above. The opt-in profile is independent of baseline ROMFS:
`python3 scripts/build_nano_gui_romfs.py` built **83,598 bytes**, selecting six
unmodified upstream core/widget/palette modules plus their MIT license.
CWriter's font interface reuses MicroPython's built-in font; no separately
licensed font bitmap is copied. Profile imports do not acquire a display.

Both clients were confirmed closed before replacing the known 1 MiB ROMFS0
partition with `build/nano-gui.romfs`, followed by an approved board reset.
No firmware build/flash or repartitioning was needed.

| Board/check | Result |
| --- | --- |
| PaperColor actual CWriter palette blit | Passed against native text pixels |
| Portrait/landscape label and humidity meter composition | Passed |
| Button-queue-driven page selection | Passed with explicitly synthetic PRESS events |
| One immutable active + latest pending image | Passed in both orientations |
| 60-second unchanged upstream refresh calls | Passed: 60,060 ms, zero extra refresh |
| Timeout, cancelled waiter and BUSY-safe GUI close | Passed |
| Full example cancellation lifecycle | Passed in run 2: cancellation drained actual BUSY and closed |
| New physical button presses / visual GUI inspection | Not performed; user unavailable |

#### Device run 1

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/nanogui-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/nanogui_adapter.py
```

Exit 0; one script/one unittest case passed, no failures or skips. This run
preceded adding the explicit full-example cancellation case. The four physical
refreshes took 30,452/30,249 ms per orientation's first/latest pair. There was
no initial blank refresh. Real SHT40/RX8130 readings populated labels/meter.
Upstream CWriter's "ABC" pixels matched native text exactly on the packed
surface. Real application button queues were fed PRESS events; this verifies
event consumption/composition, not newly generated electrical button edges.
Closing removed device entries from nano-gui/Writer registries.

Source-only imports took 274 ms. The independent 5 ms heartbeat's maximum gap
was 1,001 ms including native steps, drawing and test instrumentation; no
arbitrary 100 ms gate was introduced. GC allocated samples before/imported/
portrait/landscape/closed were 37,040 / 58,528 / 541,184 / 782,176 / 540,496
bytes. PSRAM free samples were 8,320,372 / 8,254,832 / 6,615,736 / 6,091,448 /
6,812,348 bytes; sampled minimum-free field 6,091,448, largest free block at
that point 5,767,168. Main DMA minimum-free field was 197,736 bytes.
Measurements include the test's retained Writer/Canvas references, hashes,
garbage awaiting collection and output instrumentation, not just live
application allocations; closed is not an all-locals-released leak benchmark.

Focused Ruff/ty passed with ROMFS, profile, pinned upstream and existing
unittest source search paths. Eight existing button host tests passed.

#### Device run 2: full-example cancellation

Repeated the run-1 command with isolated result directory
`build/test-results/nanogui-20261216-run2` after adding the full-example
cancellation case. Exit 0; one script/two unittest cases passed, zero failures,
skips or ignored tests. The original widget/rotation/coalescing checks passed
again: 30,452/30,489 ms for each first/latest pair and 60,060 ms unchanged
without another refresh. Imports: 276 ms; measured maximum heartbeat gap:
1,003 ms. This was a VM soft-reset run: native heap low-water fields can retain
the preceding run's history, so run 1 remains the clean-boot memory reference.

The second case ran the actual `nanogui_demo.main()`, cancelled its task during
physical BUSY, and awaited its cleanup. It propagated CancelledError only after
the waveform completed, the application waiter drained, buttons closed and the
native owner was released. This covers the complete example, not only direct
adapter calls. A separate CPython-configured
`ty check --config-file /dev/null scripts/build_nano_gui_romfs.py` also passed;
the host builder is not checked against MicroPython's reduced stdlib stubs.

#### Restored GUI-free baseline

Before removing the opt-in profile, a targeted probe confirmed the setup and
example origins `/rom/color_setup.py` and `/rom/nanogui_demo.py`, with no native
owner open. Restored the existing 55,342-byte `build/framebuffer-bridge.romfs`
to ROMFS0 and reset. Directory assertions then confirmed `gui`,
`color_setup.py` and `nanogui_demo.py` absent from the mounted ROMFS.

Ran the same upstream runner/port/jobs selection against
`tests/framebuffer_bridge.py`, using isolated result directory
`build/test-results/nanogui-baseline-20261216-run1`. Exit 0; one script/one
unittest case passed, zero failures, skips or ignored tests. The useful sensor/
RTC dashboard, clipping/blit/packing, latest-only commits, 60,060 ms unchanged
with no extra refresh, invalid palette, cancellation and safe shutdown all
passed with nano-gui entirely absent. Maximum heartbeat gap: 868 ms.
This was a clean board reset; memory samples matched the earlier `.24` run.
The native owner was closed and serial released at completion.

All device invocations were sequential on this same PaperColor; no other
device was opened and no multi-tests were run. The profile remains explicitly
experimental pending new visual/physical-button whole-profile checks in `.23`;
synthetic button events and software pixel comparisons are not substituted for
those human checks.

### Optional LVGL flush adapter qualification, 2026-12-16

Task `m5paco-b5l.22`; same identified PaperColor. Uses the pinned official
LVGL9.3 binding/build profile above, adding an allocation-free native
little-endian RGB565 tile copy into the existing 120,000-byte packed Canvas.
The source-only frontend profile currently builds to 63,766 bytes.
Runtime results and unresolved typing/whole-profile checks are separated below.

| Check | Result |
| --- | --- |
| Native tile copy build | Final native-only and optional builds passed |
| Profile Ruff formatting/lint | Passed |
| Native API stub and shared host builder ty | Passed |
| Full optional LVGL Python ty | Fails on absent external declarations; owner accepted the documented limitation on 2026-12-16 |
| Missing optional backend | Expected ImportError; baseline imports and closed owner preserved |
| Native tile / physical LVGL dashboard qualification | Run 1 passed; run 2 exposed a soft-reset failure; fixed run 3 passed five cases |
| Subsequent VM reset / offscreen binding | Run 4 passed all existing fixture assertions |
| Native-only restoration and framebuffer regression | Two cases passed; optional modules/files absent |
| Human GUI visual / physical button checks | Unperformed; whole-profile task `.23` |

An initial directory-only ty invocation printed `No python files found` due
to the repository's configured source selection; that invocation is not
counted as type-check coverage. Explicit files exposed 35 diagnostics:
the binding resolves as a namespace without runtime API declarations, plus
optional lifecycle attributes. Lifecycle accesses were narrowed explicitly.
No fake LVGL exports, `Any` escapes or checker suppressions were introduced.
The pinned binding supplies generated C/metadata, not a compatible complete
`.pyi` surface. Pylance stub-authoring tools are unavailable in this session;
generic tool search did not expose them. Full optional Python typing remains
an explicit unresolved verification item, not a passing check.

The shared GUI builder was renamed to `scripts/build_gui_romfs.py`, selecting
`nano-gui` or `lvgl` explicitly, rather than duplicating staging logic.
Rebuilding nano-gui through it produced the identical SHA-256
`710f705b6631a8d548475fee2b51751d5fa90d91c6b981e8a516e1712a379d7d`.
The historical nano-gui commands above retain the builder's then-current name.

Before any firmware change, mounted only `profiles/lvgl` and attempted its
adapter import on the native-only firmware. Expected/actual:
`ImportError: no module named 'lvgl'`. The probe then successfully imported
`papercolor` and `papercolor_framebuf` and asserted no native owner was open.
The temporary host mount ended normally; it installed no device files.

#### Optional firmware and device run 1

The final USB-free `python3 scripts/build_firmware.py --profile lvgl 4` build
used the existing pins/container and explicit tightly packed RGB565 row
alignment. Merged BIN: **2,385,296 bytes**, SHA-256
`09f5ed754fa0fdad92924a4185be846bb0cfea6747429733524227909a38492b`.
Application: **2,319,760 bytes**, SHA-256
`8d5398c11447cba9445167f57e50da6cadbe34f918a7713ca332e31a43a6f9de`;
headroom **825,968 bytes**. Partition tables compared byte-identical to the
qualified native profile.

With both clients confirmed closed, used the already approved exact-device
esptool workflow (the custom-board mpflash limitation is recorded above):

```sh
esptool --chip esp32s3 \
  --port /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --after watchdog-reset write-flash --flash-mode keep \
  --flash-size keep --flash-freq keep 0x0 \
  build/M5STACK_PAPERCOLOR-lvgl/firmware.bin
```

Exactly the selected PaperColor MAC `44:1b:f6:c1:33:3c` was written; esptool
verified its hash. Ordinary write-flash sector erasure covered only the image
range `0x00000000..0x00246fff`; no whole-flash erase/format was requested.
The returning runtime identified `M5STACK_PAPERCOLOR-lvgl`, LVGL9.3 and the new
native converter. Separately deployed the 63,766-byte `build/lvgl.romfs`
to the confirmed ROMFS0 and reset.

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/lvgl-adapter-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/lvgl_adapter.py
```

Exit 0; one script/three unittest cases passed, zero failures, skips or ignored
tests. Native tests covered little-endian RGB565, all six indices, both logical
geometries, negative/right/bottom clipping, odd-pixel neighbor preservation,
input reuse, overlapping buffers and invalid-length rejection before mutation.
Callback tests covered non-last/last tiles and exactly one buffer-ready
acknowledgment even after a copy error; the stored error prevented commit.

Real LVGL used 14 tile flushes per orientation's first/latest update sequence,
producing only two physical refreshes in 30,650/30,696 ms. Synthetic B/C PRESS
events traversed the real application queues and LVGL keypad/group callbacks,
selecting CLOCK. All recorded flush/input callbacks ran on the VM thread.
An approved new 4,096-byte SD file was written/synced/read and removed during
physical panel BUSY. No existing file was overwritten or storage formatted.
After both orientations, **60,053 ms** of repeated unchanged commits produced
zero additional physical refreshes. Both clients closed safely.

Measured heartbeat maximum gap: **2,099 ms**, including consecutive initial
composition/commits, input and SD work before yielding; not a phase-isolated
native latency measurement. GC allocated before/portrait/landscape/closed:
166,928 / 653,104 / 924,672 / 61,984 bytes. PSRAM free:
7,804,272 / 6,492,864 / 6,492,864 / 7,803,592 bytes, low-water 6,492,736.
Main DMA free: 201,844 / 196,820 / 196,820 / 199,396 bytes, low-water 195,428.
These include LVGL, fixtures and instrumentation; the initial sample follows
the native unit tests, so their allocator low-water history remains.
New visual/physical-button human checks are not claimed.

#### Device run 2: failed soft-reset regression

Same optional firmware/ROMFS, source `805e0bc` plus the uncommitted `.22`
implementation and expanded tests. Extracted the native case into
`tests/rgb565_tiles.py`; the GUI script now also checks BUSY-close refusal,
zero-timeout waits, full application cancellation and allocation recovery.
Ruff passed; explicit native test typing passed. Optional Python typing still
fails with 30 missing LVGL API declarations; no fabricated stubs were added.

Repeated the run-1 command with result directory
`build/test-results/lvgl-adapter-20261216-run2` and both explicit files,
`tests/rgb565_tiles.py tests/lvgl_adapter.py`. Expected five passing cases;
exit 1, native script passed one case, GUI script ran four with one pass and
three errors. No skipped/ignored tests. Console, `_results.json` and failure
`.exp`/`.out` files are retained in that directory.

The callback test passed. The physical integration, application cancellation
and allocation recovery failed at the same constructor operation:

```text
tests/lvgl_adapter.py:107 exercise -> TrackedBridge.__init__
  /rom/lib/papercolor_lvgl.py:31 LVDisplay.__init__
MemoryError: memory allocation failed, allocating 1008740328 bytes

tests/lvgl_adapter.py:256 cancel_application -> await application
  /rom/lvgl_demo.py:61 main -> LVDisplay.__init__
  /rom/lib/papercolor_lvgl.py:31
MemoryError: memory allocation failed, allocating 1008740328 bytes

tests/lvgl_adapter.py:287 test_allocation_failure_and_recovery -> LVDisplay()
  /rom/lib/papercolor_lvgl.py:31
MemoryError: memory allocation failed, allocating 1008740328 bytes
```

The cancellation test also printed `Task exception wasn't retrieved` for the
same failed application task. None of these three cases qualifies as a pass.
An explicit post-run probe observed `native_open False`,
`lv_initialized True`, LVGL9.3.

Inspection found that ESP32 reinitializes the GC heap on soft reset without
clearing the binding's registered root pointers/initialization flags.
`lvgl_mod___init__` consequently skips `lv_init`, leaving pointers into the
discarded heap. Added a variant-only `MICROPY_PORT_INIT_FUNC` calling the
binding's own `mp_lv_deinit_gc()` before user Python starts. This clears only
LVGL VM state, not the native panel singleton or physical BUSY. Rebuild and
repeat-run verification follow; the failed evidence above is preserved.

#### Device run 3: soft-reset fix and expanded qualification passed

Rebuilt optional firmware with the variant-only VM hook:
`python3 scripts/build_firmware.py --profile lvgl 4` (exit 0).
Merged image **2,385,312 bytes**, SHA-256
`8b42a64f156b6647b4f089e12cc9421f807e65b2a95da70a0e37209473e22ce9`;
application **2,319,776 bytes**, SHA-256
`fa953de969e320aa1f6934d09583e74487e193052afb349bafed4a8d26ad74bc`,
headroom **825,952 bytes**. Partition tables remain identical. With native
ownership confirmed closed, flashed only the same approved PaperColor using
the esptool command above; written hash verified, ROMFS unchanged.
Returning identity was `441bf6c1333c`, `M5STACK_PAPERCOLOR-lvgl`, LVGL9.3,
with the native converter and `/rom/lib/papercolor_lvgl.py`.

The identity probe deliberately imported/initialized LVGL before the runner
soft-reset the VM again. Repeated the exact run-2 command, changing only the
result directory to `build/test-results/lvgl-adapter-20261216-run3`.
Exit 0: two scripts/five cases passed, no failures, skips or ignored tests;
console and `_results.json` agree. The former soft-reset failure is resolved,
not removed from the historical report.

Native tiles and exactly-once callbacks passed. Physical composition again
used 14 flushes per orientation and only first/latest panel images:
30,644 ms portrait and 30,691 ms landscape for two refreshes each.
The approved 4,096-byte new SD-file roundtrip completed during physical BUSY
and removed only that new file. Unchanged **60,056 ms** caused zero refreshes.
Active `wait(0)` timed out explicitly and close refused BUSY without deleting
GUI/input state. The actual complete example cancelled during BUSY, drained
the waveform and closed safely. Heap exhaustion caused explicit MemoryError;
after releasing pressure, a new bridge opened/closed successfully without
leaking native ownership.

Instrumented maximum heartbeat gap **2,068 ms**. GC allocation
before/portrait/landscape/closed: 47,264 / 654,800 / 925,360 / 62,400 bytes.
PSRAM free: 8,320,372 / 6,615,736 / 6,615,736 / 7,860,928;
low-water 6,615,608. Main DMA free:
201,844 / 196,820 / 196,820 / 199,396; low-water 195,428.
These are whole-fixture measurements before the later heap-exhaustion case,
not isolated operation peaks or a new latency gate.

Host checks: Ruff and explicit native declaration/builder/native-test typing
passed. The initial pytest command failed because pytest is not installed;
the existing standard-library runner then passed all 20 related cases:
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest
tests.host.test_papercolor_display tests.host.test_papercolor_sd`.
No dependency was installed. Bare project `ty check` reports eight diagnostics;
with `--extra-search-path romfs/lib`, only the four pre-existing diagnostics
in unchanged `papercolor_rgb.py` remain. The optional profile still has 30
missing LVGL API declarations and is not reported type-clean.

After another VM soft reset, reran the existing offscreen fixture:

```sh
mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  run tests/lvgl_build.py
```

Exit 0, `LVGL build checks passed`; console retained at
`build/test-results/lvgl-soft-reset-20261216-run4/console.log`.
This existing direct-mpremote fixture has no runner `_results.json`.
Its assertions passed: 912,000 rendered bytes, 34 flushes, 25 frames,
five events, 20 ms maximum heartbeat gap and 59,152-byte GC peak.
It deleted the offscreen display and deinitialized LVGL. Its heap low-water
values include the preceding intentional exhaustion, not a fresh-boot peak.

#### Native-only restoration

`python3 scripts/build_firmware.py 4` passed with the final shared header.
Merged **1,878,944 bytes**, SHA-256
`4570bcd3ed2f706d526505731b3460eb88faf5b95245fad8d7d56a63b228e0e0`;
application **1,813,408 bytes**, SHA-256
`984b9c7920ced073f6901dbd6247dc4379c2b52fec9e6d3377058b93205f6bbe`,
headroom **1,332,320 bytes**. Both builds' partition tables compare identical.
Native owner was confirmed closed before exact-device esptool restoration;
the written image hash verified and the same PaperColor returned.

The first returning identity probe exited 1 because it incorrectly asserted
`sys.implementation._build == 'M5STACK_PAPERCOLOR-romfs'` (the host output
directory suffix). Actual runtime printed `_build='M5STACK_PAPERCOLOR'`,
the correct base variant. Traceback: `<stdin>`, line 1, `AssertionError`.
Its chained ROMFS deployment/reset did not execute. Corrected identity and
baseline qualification follow; no second firmware write is needed for this
probe error.

The corrected exact-device probe passed for base variant
`M5STACK_PAPERCOLOR`, native converter callable and no open native owner.
Deployed the separate 55,342-byte `build/framebuffer-bridge.romfs` into
confirmed ROMFS0 (1 MiB) and reset. Baseline board/Canvas imports passed;
assertions confirmed both GUI profiles' files absent. `import lvgl` raised
the expected `ImportError: no module named 'lvgl'`.

Repeated the upstream command with result directory
`build/test-results/native-rgb565-20261216-run1` and explicit selections
`tests/rgb565_tiles.py tests/framebuffer_bridge.py`. Exit 0: two scripts/two
cases passed, no failed, skipped or ignored tests; console and `_results.json`
agree. The native converter passed without LVGL. Existing framebuffer tests
passed real drawing, immutable first/latest composition, timeout,
cancellation and BUSY-safe shutdown; **60,060 ms** unchanged caused no extra
refresh. Instrumented maximum heartbeat gap **872 ms**. The baseline image is
left installed with the display safely closed, not an optional GUI image.

### Phase-level responsiveness measurements, 2026-12-16

Task `m5paco-b5l.27`, same selected PaperColor and the native-only image/ROMFS
from the restoration above. Firmware source `e077014`; the new
`tests/display_latency.py` fixture is transferred by the runner, not installed.
No production path, buffer policy or latency threshold is changed.
MicroPython cannot run the CPython sampling/cProfile backends; bounded
`ticks_us()` wall measurements and a 5 ms asyncio input/heartbeat task are used.
These are elapsed times, not CPU-time samples.

| Check | Result |
| --- | --- |
| Fixture Ruff and explicit ty | Passed with `romfs`, `romfs/lib` and device unittest search roots |
| Three-cycle phase/input/SD capture | Run 1 idle-output timeout; run 2 passed one case / three physical cycles |
| Optimization | None; no application-specific latency budget has been established |

#### Run 1: runner idle-output timeout

Both native clients were closed, then a targeted hard reset established a
fresh boot before measurement. Command:

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/display-latency-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/display_latency.py
```

Fixture SHA-256
`bdd19a7338baa23b818d15e3483320d29d2f51254693c8422a873d718ff66e4c`.
Expected one passing case with three physical cycles and timing JSON.
Exit 1: case started but produced no terminal result before
`timeout waiting for first EOF reception`. No timing JSON was captured;
this is not a pass. Console, `_results.json` and failure output are retained.
The runner's fallback individual-case count is not evidence that five
fixture cases ran: this script defines one case, whose completion was unseen.
There is no device exception traceback in the captured output.

The existing pyboard transport uses a 10-second idle-output timeout. The
fixture had no intermediate output during three ~15-second waveforms.
A later resume-only probe observed native open/BUSY/SD all false, so no reset
or rail cutoff was used as timeout recovery. Added five-second telemetry only
in the cooperative waveform-wait phase, outside synchronous operation timers.
Its small reporting cost remains included in waveform heartbeat observations.

#### Run 2: three-cycle capture passed

After confirming both clients closed, hard-reset only the selected board and
repeated the command with result directory
`build/test-results/display-latency-20261216-run2`. Exit 0: one script/one
case passed, zero failures, skips or ignored tests; console and `_results.json`
agree. Raw per-operation times, GC deltas, heartbeat/input observations and
nine heap snapshots are retained in its console JSON.

Three real SHT40/RTC dashboards were rendered/refreshed. First cycle measured
upload/start separately; the next two measured normal `Canvas.show()` with
test-only timing around its unchanged native calls. Every phase queued a
synthetic PRESS into the real B-button event queue and verified consumption by
the 5 ms application poller. These are queue-to-application latencies, not
physical switch/debounce measurements. SD used the existing default 1.32 MHz:
all three verified 4,096-byte write/sync/read roundtrips started and finished
inside physical BUSY. The dedicated new test file was removed, the initial
directory entry set restored, and both native clients closed with original
display power restored.

| Synchronous operation | Observed milliseconds |
| --- | ---: |
| Display + PMIC initialization, 3 samples | 56.597-60.762 |
| Packed Canvas allocation, 3 | 7.912-12.659 |
| Native 48,000-byte RGB565 tile conversion, 3 | 18.060-18.082 |
| Actual SHT40 measurement, 3 | 11.894-11.921 |
| Actual RX8130 read, 3 | 3.160-3.210 |
| Native dashboard drawing, 3 | 5.580-5.613 |
| 120,000-byte immutable snapshot, 3 | 20.072-20.911 |
| Native conversion/upload, 3 | 126.094-126.109 |
| Native refresh start, 3 | 365.370-365.414 |
| Complete changed Canvas commit, 2 | 505.512-505.519 |
| Unchanged Canvas commit, 2 | 4.228-4.229 |
| SD open / mount, one each | 343.094 / 53.837 |
| SD 4,096-byte durable roundtrip, 3 | 187.638-192.938 |
| Sleep / wake-reset, 3 each | 0.115-0.117 / 31.248-31.256 |
| Safe close + PMIC restoration, 3 | 5.160-5.177 |

Physical BUSY after refresh-start returned lasted 14.699-14.728 seconds.
It remained cooperative: measured waveform-phase heartbeat maximum 40.075 ms.
This includes real Buttons polling and five-second telemetry; its difference
from the earlier minimal native heartbeat needs separate poller attribution.
Worst queued-input observations were 544.933 ms during a changed commit,
405.138 ms during isolated refresh start and 232.683 ms during SD I/O.
Even short-operation input observations include ~33 ms of poller/measurement
overhead; they are not attributed entirely to the native operation.

Active PSRAM free was stable at **7,139,900 bytes** in all three cycles;
boot low-water **7,139,900**. Main DMA active free was **197,764**,
boot low-water **196,732**. The first cycle has no Canvas-retained snapshot;
later active GC allocations include the extra 120,000-byte immutable image.
The fixture's separate 48,000-byte source tile, 4,096-byte SD payload and
growing telemetry are test overhead, not new production buffers. GC deltas
are net allocation at sampled boundaries, not peaks; `null` means unmeasured.
No optimization has been introduced on the strength of these measurements.

A targeted, resume-only five-sample probe with both native clients closed
isolated poller/counter costs (microseconds):

```text
Buttons.update():             26209, 26032, 26026, 26023, 26029
Buttons.update(ticks_ms()):      224,   126,   126,   126,   126
gc.mem_alloc():                 6177,  6054,  6049,  6045,  6049
```

Each operation was timed with `ticks_us()`/`ticks_diff()` in a five-iteration
loop; the timestamped variant used the existing public `now` parameter.
The actual default poller imports `ticks_ms` inside every call; all individual
Button methods already cache their clock functions. This is measured poller
overhead, not a 26 ms native BUSY call. No physical input was synthesized by
changing GPIOs; the probe installed/closed only its own Buttons owner.

Run-2 source is preserved at
`build/test-results/display-latency-20261216-run2/source.py`, SHA-256
`ae1a35be4e3f4232110b3966fc18317250dcd225fd6d0fc2a415281f31d1ef75`.
Removed per-operation GC scans from the next fixture version: they were
outside operation timers but delayed queued-input consumption. Heap snapshots
remain outside timed phases. The real default Buttons polling is retained to
match existing applications; no production optimization is hidden in the
measurement refinement. Repeat capture follows.

#### Run 3: USB reset/re-enumeration race, no tests executed

The refined fixture passed Ruff and explicit ty. After targeted reset, the
runner was launched before USB serial had finished returning. Same command
with result directory `build/test-results/display-latency-20261216-run3`
exited 2 during feature detection:

```text
error: could not detect test instance
could not enter raw repl: write failed: [Errno 19] No such device
```

No fixture case ran and no timing/pass is claimed. Console is retained;
startup did not produce `_results.json`. Re-enumeration/identity must succeed
before the next runner invocation. No additional flash or erase is needed.

#### Run 4: final counter-free timing windows passed

Read-only USB inspection matched serial `441bf6c1333c0000`, VID/PID303a:4001;
a targeted probe confirmed unique ID `441bf6c1333c`, native base variant and
both clients closed. No further reset was issued before the runner.
Repeated the same command with result directory
`build/test-results/display-latency-20261216-run4`. Fixture SHA-256:
`aa1a772d9a79593aa26c38564e74e964c005faa19330df0ffe0b5cf1b0c93a8a`.
Exit 0: one case passed with three real refresh cycles and SD roundtrips;
zero failed, skipped or ignored. Console and `_results.json` agree.
Ruff/explicit ty passed for this exact fixture.

Final operation times below exclude GC-counter scans; per-cycle heap snapshots
are still outside operation timers. JSON `samples_name_us` contains name/time
pairs, not the earlier run's GC-delta triples.

| Synchronous operation | Final milliseconds |
| --- | ---: |
| Display + PMIC initialization, 3 samples | 56.567-57.316 |
| Packed Canvas allocation, 3 | 7.924-12.681 |
| Native 48,000-byte RGB565 conversion, 3 | 18.052-18.072 |
| SHT40 / RX8130, 3 each | 11.859-11.885 / 3.152-3.168 |
| Dashboard drawing / 120,000-byte copy, 3 each | 5.575-5.591 / 20.077-20.906 |
| Native conversion/upload, 3 | 126.092-126.096 |
| Native refresh start, 3 | 365.360-365.421 |
| Complete changed / unchanged Canvas commit, 2 each | 505.489-505.509 / 4.232-4.246 |
| SD open / mount, one each | 400.148 / 53.840 |
| SD 4,096-byte durable roundtrip, 3 | 187.984-193.033 |
| Sleep / wake-reset, 3 each | 0.107-0.110 / 34.001-34.120 |
| Safe close + PMIC restoration, 3 | 5.150-5.161 |

Queued-input maximum during changed commits was **533.002 ms**; corresponding
heartbeat maximum **533.058 ms**. SD roundtrip input maximum was **220.454 ms**.
Waveform-only application heartbeat remained **40.070 ms**, including the
measured ~26 ms default Buttons poll. The full physical BUSY period was
14.724-14.735 seconds, not a blocking VM call. Active PSRAM/DMA free and
low-water values matched run 2. A final resume-only probe confirmed display
and SD closed; baseline native firmware/ROMFS remains installed.

**Decision:** retain the current production implementation. The largest
single synchronous display phase is refresh-start (~365 ms), followed by
upload (~126 ms); an explicit complete commit costs ~506 ms. Initial GUI
qualification maxima of ~0.87/1.0/2.1 seconds included consecutive application
work before yielding, rather than a single long waveform wait. The earlier
100 ms heuristic is not an acceptance requirement, and no demonstrated
application deadline justifies new chunking, workers or buffers.

If a later application requires shorter input delay, agree its specific budget
first. Candidate work is now concrete: separate consecutive application work
with yields, use the existing timestamped Buttons API where appropriate, or
investigate the native start/upload phases. None was silently adopted here.
There is no production before/after speedup or extra memory cost to claim;
the repeated measurements complete the task without speculative optimization.

### LVGL acceptance decision, 2026-12-16

The project owner explicitly accepted the external LVGL native-binding typing
limitation after the runtime results above. `.22` can therefore close against
implementation commit `e077014` and its five passing native/LVGL cases,
subsequent offscreen/soft-reset fixture, two native-only regression cases and
20 host cases. This decision changes no source, firmware, ROMFS or test result;
no repeated hardware run is implied.

The optional Python check still has 30 missing API-declaration diagnostics.
Those are not suppressed, replaced by fabricated stubs or counted as passes.
Whole-profile `.23` still requires its remaining integration cycles and actual
human visual/button observations. User availability for those observations is
now confirmed, but availability is not advance verification.

### USB/Wi-Fi/BLE qualification, 2026-12-16

Task `m5paco-b5l.15`. User approved the second attached ESP32-S3 as a dedicated
BLE peer; existing approved Wi-Fi credentials remain runtime-only and are not
reproduced here. Both boards initially reported BLE inactive; PaperColor Wi-Fi
was inactive and its display/SD clients closed.

| Board | USB serial / physical path | Runtime |
| --- | --- | --- |
| PaperColor | `441bf6c1333c0000`, USB0:2 | `M5STACK_PAPERCOLOR`, MicroPython1.30.0-preview; native image `4570bcd3…` documented above |
| Approved ESP32-S3 peer | `f412fa813b8c0000`, USB0:1 | `ESP32_GENERIC_S3`, MicroPython1.30.0-preview; existing firmware, not rebuilt/flashed |

| Check | Result |
| --- | --- |
| Direct-address BLE connect/disconnect | Passed |
| Bidirectional fixed-payload GATT | Passed |
| Approved Wi-Fi functional exchange/cleanup | Passed: DHCP, DNS and explicit disconnect/disable |
| USB REPL with ROMFS/peripheral workload | Passed: host-verified 1,024-byte challenge during connected sensor/RTC/display work |

#### BLE run 1

No single-board workers were active. The pinned checkout's multi-test runner
executed these two tests sequentially, with exactly two explicit board roles:

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-multitests.py \
  --trace-output --permutations 1 \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:1:1.0 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/usb-radio-20261216-ble-run1 \
  multi_bluetooth/ble_gap_connect.py \
  multi_bluetooth/ble_gatt_data_transfer.py
```

Exit 0: two passed, zero failed/skipped/ignored; console and `_results.json`
agree. PaperColor was peripheral, approved generic board central. Peers used
the exact address relayed over the host runner; no radio scan or unrelated
connection was needed. GAP verified disconnect initiated from both ends.
GATT verified `central0central1central2central3`, four `message0`-`message3`
notifications, completion `OK` and disconnect. Both fixtures disable BLE in
`finally`. USB carried live test-control/event exchanges throughout.
This proves functional BLE traffic, not merely module/identity availability.

#### Wi-Fi / USB run 1

The explicit fixture `tests/wifi_usb.py` passed Ruff and scoped ty, then ran
only on the approved PaperColor using the installed client's existing command:

```sh
mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  run /dev/stdin
```

A host Python process read the already approved values from local Beads into
RAM, appended a runtime `run(ssid, password, challenge)` call to the
credential-free fixture source, and supplied it on the child's stdin.
Credentials were never put in source files or process arguments. Both values
were redacted from captured output before writing
`build/test-results/usb-radio-20261216-wifi-run1/console.log`.
The original credential comment is not reproduced here.

Exit 0. This is a direct-mpremote, runtime-parameterized assertion fixture,
as supported by the checkout test README; it produces no `_results.json`.
No replacement test runner or additional package was installed.
Expected/actual markers:

```text
approved Wi-Fi DHCP and DNS exchange passed
ROMFS sensor/RTC and native display SPI work while Wi-Fi connected
USB_CHALLENGE_SHA256 785b0751fc2c53dc14a4ce3d800e69ef9ce1009eb327ccf458afe09c242c26c9
Wi-Fi and USB checks passed; radio disabled
```

The host sent the actual 1,024-byte challenge as runtime input and independently
verified the returned SHA-256 with CPython hashlib. The device connected only
to the approved AP, obtained DHCP configuration and resolved `example.com`;
no Wi-Fi scan or unrelated peer connection was performed. While connected,
real SHT40/RX8130 reads and a native 120,000-byte display SPI upload succeeded.
No physical panel refresh is claimed for this fixture. It closed the display,
disconnected Wi-Fi and asserted the interface inactive/disconnected.
Both BLE fixtures and the Wi-Fi fixture restore their owned radio resources;
simultaneous Wi-Fi/GATT throughput is not a claim of this qualification.

Fixture SHA-256:
`9c327f222c16f24be8e40c153eca27b87e1e44b488369bf2d2e46d5fe0f22fea`.
The pinned ESP32 WLAN implementation explicitly selects `WIFI_STORAGE_RAM`,
not persistent credential storage. Final resume-only probes confirmed
PaperColor BLE/Wi-Fi inactive, display/SD closed, and peer BLE inactive.
Both serial ports were released. No firmware or ROMFS update was needed.

### ES8311 speaker qualification, 2026-12-16

Task `m5paco-b5l.13` was claimed only after `.15` was verified/committed/closed.
Existing owner approval covers known tones no longer than 2 seconds each,
starting conservatively and no more than 5% digital amplitude, muted
startup/shutdown, no headphones, and audio codec/I2S/shared-rail control.
Actual listening and Button B observations are still required, not implied by
that approval.

On the unchanged native-only baseline firmware/ROMFS described above, a
resume-only identity assertion matched PaperColor `441bf6c1333c`.
Read-only `Pin(45).value()` / `Pin(46).value()` returned **0 / 0** (exit 0).
No codec write, power enable, I2S setup or speaker output occurred in this
preflight. Speaker implementation/functional acceptance remain pending.

Host preparation: the initial focused Ruff invocation failed on import
ordering, legacy percent formatting and aggregate-cleanup broad-catch lint
rules; ty was not reached. After correction, ty identified five nullable
resource accesses. Explicit internal ownership assertions now guard those
invariants. Final `ruff format`, `ruff check`, and
`ty check --extra-search-path romfs/lib --extra-search-path
upstream/micropython/micropython-lib/python-stdlib/unittest
romfs/lib/papercolor_audio.py tests/speaker.py` all passed.
Cleanup intentionally collects all resource failures and raises the combined
result; its scoped Ruff exception does not suppress errors or typing.
The existing MicroPython unittest device runner is retained, not MPFlash's
host-only pytest conventions.

Built `build/speaker.romfs` with
`mpremote romfs --no-mpy --output build/speaker.romfs build romfs`:
**61,420 bytes**, SHA-256
`7cdcdfd9ac76998eca9c99f06ac9923ec4b8b5f426eb04eb7c5408bf1ae59253`.
The explicit target `resume romfs query` succeeded: partition **0**, **1 MiB**,
existing valid baseline image (reported payload size 55,336 bytes).
The new source-only image fits and includes no optional GUI dependencies;
firmware rebuild/reflash is unnecessary. The prior baseline image is retained
on the host for restoration.

Deployment to the approved PaperColor's ROMFS partition 0 completed (exit 0).
The following ordinary `mpremote ... exec` deliberately soft-reset the idle
VM, reasserted the unique ID, imported `papercolor_audio` from the deployed
image, and verified GPIO45/GPIO46 remained **0 / 0**. Runtime still reports
`M5STACK_PAPERCOLOR`, MicroPython 1.30.0-preview; no firmware write occurred.
Thus import has no audio power/amp side effect. Audible playback and physical
Button B acceptance have not yet run.

#### Speaker run 1 — automated pass, listening incomplete

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/speaker-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/speaker.py
```

Exit **0**, console and `_results.json` agree: **3 individual cases passed**,
no failures/ignored tests. Driver SHA-256
`b496be00993a61b25aab930fc64367ec489c0b35a2b50c25fb2b4b8ad81e1f98`;
fixture SHA-256
`75544e9ca2e2e5e5db0ccc911b910cbda0f77218fcaa715e97f2367116185ec7`.
Artifacts: `build/test-results/speaker-20261216-run1/`.

Native runtime repr reports I2S0, BCLK40, WS41, DOUT38, MCLK42, TX,
16-bit stereo, 44,100 Hz and 4,096-byte DMA buffer.
Actual ES8311 readback matched `01=B5`, `02=18`, `09=0C`, `32=9F`.
The source-configured clocks are WS=44.1 kHz, BCLK=32×WS=1.4112 MHz and
MCLK=256×WS=11.2896 MHz; no external logic-analyzer measurement is claimed.
The codec takes BCLK as its clock source with the exact-board multiplier.
Explicit SDPIN16 configuration and -16 dB DAC gain intentionally differ from
the vendor callback's omitted word-width write and +16 dB gain.

Two 300 ms PCM writes (441 Hz at 1%, 882 Hz at 2.5%) completed/drained in
**312 / 314 ms**. Shared-rail retention, competing clock-owner rejection,
injected codec-start failure, and KeyboardInterrupt during an actual allocated
I2S session all passed, with amplifier mute and power restoration.
The user physically pressed/released B; the test captured **PRESS / RELEASE**
while audio clocks were open and then closed everything successfully.

**Listening did not pass:** the user reported **"one, very very soft"**.
Do not treat the automated PCM transfer result as two audible tones.
Keep the task in progress and repeat clearer bounded tones within the existing
5% / 2-second-per-tone approval; no permission expansion is needed.

#### Speaker run 2 — automated pass, listening still incomplete

Repeated the same runner command/selected board into the separate result
directory `build/test-results/speaker-20261216-run2`, with fixture SHA-256
`0d27b46c44e25be6e5615c56fb65cee0562f3e8336fc51d7f32c50622e3f26b5`.
Driver/firmware/ROMFS were unchanged. Ruff/format/scoped ty passed before
execution. The fixture preallocates its larger PCM array and plays
**441 Hz / 4% / 600 ms**, then **882 Hz / 5% / 600 ms**, with a one-second gap.
No gain increase or approval expansion occurred.

Exit **0**, console and `_results.json`: **3 cases passed**, no failed/ignored
tests. PCM transfer/drain elapsed **612 / 615 ms**; codec readbacks, cleanup,
ownership and physical B **PRESS / RELEASE** passed again.
However, the user again reported **"Only one tone"**. Listening acceptance
remains incomplete despite the automated pass; no task closure or success
claim. Clarify observation/timing before changing clock/gain behavior.

The user clarified they were listening before playback and heard only one
short tone, then requested longer tones. The next fixture uses **1.5 seconds
per tone**, still within the existing 2-second bound, with unchanged 4% / 5%
PCM amplitude and -16 dB DAC gain. This is not a driver/clock fix or a passed
listening result.

#### Speaker run 3 — longer tones confirmed

Same exact runner/board/selection, separate
`build/test-results/speaker-20261216-run3`; fixture SHA-256
`642e27c21214e719f2942440f0d43e264253ffe04e38676afc2950caa9b337c6`.
Ruff/format/scoped ty passed before execution. Driver/firmware/ROMFS remained
unchanged. Exact-board register reference:
M5Unified `fb20bf98cf73416bf15e004cd4b2237972900f7d` (clean checkout).

Exit **0**, console and `_results.json`: **3 cases passed**, no failed/ignored
tests. The 1.5-second 441/882 Hz writes completed/drained in **1,515 / 1,513 ms**.
The user confirmed **"low tone, pause, hogher tone"** and physically
pressed/released B; both B events were captured again. This qualifies the
requested longer known playback at the approved quiet levels, not the
previously unconfirmed shorter/softer notes.

| Speaker acceptance | Result |
| --- | --- |
| Explicit native I2S / codec setup | Passed; runtime configuration and hardware register readbacks |
| Known quiet playback | Passed for two 1.5-second low/high tones, actual user confirmation |
| Button B while audio clocks open | Passed; actual PRESS and RELEASE |
| Shared rail / exclusive clocks | Passed; no cutoff of a second power lease, competing clock claim rejected |
| Start failure / interrupted write | Passed; amp muted, real I2S released, original power restored |
| Subsecond listening / external clock measurement | Not qualified; retain run 1/2 observations, no logic-analyzer claim |

Final resume-only probe (exit 0) confirmed GPIO45/GPIO46 **0 / 0**, no shared
audio power leases or clock owner, and the installed
`/rom/lib/papercolor_audio.py` SHA-256 exactly matched the tested driver.
Serial port released; final focused Ruff/format/scoped ty and
`git diff --check` all passed. The verified source-only ROMFS remains installed.

### ES7210 microphone qualification, 2026-12-16

Task `m5paco-b5l.14` was rechecked ready and atomically claimed after `.13`
was committed/closed. Existing approval permits at most five-second RAM-only
captures of deliberate claps/an external tone in a quiet area without private
conversation. Samples must be discarded; initial amplifier stays disabled.
No AEC or simultaneous TX/RX is authorized or claimed by this qualification.

Source search first:
[CheckMIM ES7210 query](https://checkmim.com/?q=es7210) returned no packages.
A real MIT Python candidate exists in
[PyDevices](https://github.com/PyDevices/pydevices/blob/235dc522f057e253a6dfce0c78b86d678c13ef0e/drivers/codec/es7210.py):
its CoreS3/Tab5 `m5` profile enables MIC2 gain `0x1B`, unlike PaperColor's
`0x00`, and its constructor immediately configures the codec. It is not a
PaperColor drop-in or a separate ES7210 MIP package. The other indexed
`es7210_driver` explicitly labels itself cold-generated/unverified.
Rather than adding unrelated board profiles/automatic initialization, this
implementation ports only the existing, licensed, pinned M5Unified
PaperColor sequence (`fb20bf98cf73416bf15e004cd4b2237972900f7d`) and reuses
native `machine.I2S` RX. This is not a claim that no Python ES7210 driver exists.

Speaker and microphone now share one internal lifecycle for the actual shared
rail, clock ownership, amplifier mute and error cleanup, while retaining
separate TX/RX public APIs. The speaker configuration and public API are
unchanged; its hardware suite must pass again before accepting the extraction.
The new explicit capture fixture reads 0.25 seconds of startup data plus
2 seconds of measurement, stops/closes the ADC/I2S before analysis, returns
only numerical summaries and zeroes both caller-owned arrays in `finally`.
It checks native configuration/readbacks, elapsed rate, clipping and later
quiet/stimulus contrast. Neither imports nor the unittest lifecycle suite
start a normal capture automatically.

Focused `ruff check`, `ruff format` and scoped `ty check` passed for
`romfs/lib/papercolor_audio.py`, `tests/speaker.py`, `tests/microphone.py`.
Device qualification remains pending.

Built/deployed only `build/microphone.romfs`, **64,152 bytes**, SHA-256
`9bb55d73a53d434443b6513b88657b70d68371639b7b518a3561a3be2e70c413`,
to the already qualified 1 MiB ROMFS0 partition (exit 0).
Firmware remains the native-only baseline. Pre-deploy identity/display/SD/audio
idle assertions and post-soft-reset import assertions all passed; importing
either class left GPIO45/GPIO46 **0 / 0**.

Source SHA-256:

- Shared driver: `660e310e4b13982b9d85ff2eefc17c3957aca2f75d49e2b99c7bb24543a440ee`.
- Microphone fixture: `078f39277b41129e4d1af098bb20ccd2add8e1ac1d2d0072a978e1f5898ee296`.
- Speaker fixture: `449247ec956701923ca57b000c793e9bf47af00cb97015deb7ad0096ddbe6b9c`.
- Board module in this image: `f354bd620d4b9cce7027d27642a6cf23d6661338f3d83b4e7d97fb5a516d0136`;
  this includes the unrelated, pre-existing local button-name aliases with
  unchanged GPIO values. That edit is preserved and excluded from this task's
  commit.

#### Microphone/shared-lifecycle run 1

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/microphone-20261216-lifecycle-run1 \
  /home/jos/mypython/m5-paper-color/tests/microphone.py \
  /home/jos/mypython/m5-paper-color/tests/speaker.py
```

Exit **0**, console and `_results.json` agree: **5 cases passed** across two
files, no failures/ignored tests. RX codec-start failure, interruption after
real native RX allocation, opposing TX clock rejection and retaining a second
power lease all passed. These brief RX initializations export no audio samples.
Speaker regression passed all three original cases: **1,516 / 1,512 ms** PCM
transfer/drain, physical B **PRESS / RELEASE**, cleanup and codec readbacks.
The user again confirmed **"Low tone, pause, higher tone"** and pressed B.
This verifies the shared-lifecycle extraction did not break qualified playback.
Normal microphone quiet/stimulus analysis remains pending.

#### Quiet capture run 1

Ran the fixture's explicit `capture()` using the installed
`mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 mount
upstream/micropython/micropython-lib/python-stdlib/unittest run /dev/stdin`.
Host stdin contained the credential-free fixture with
`__name__='microphone_fixture'` and an appended `capture()` call, so its
unittest entry point was not rerun. Mounting only the existing test dependency
avoided installing anything on the device. This is the README-supported
direct parameterized fixture route, not a replacement runner.

Exit **0**; logs and numerical-only `capture.json`:
`build/test-results/microphone-20261216-quiet-run1/`.
No `_results.json` is expected for a direct-mpremote assertion invocation.
Runtime repr verified I2S1 RX, BCLK40, WS41, DIN39, MCLK42, 16-bit stereo,
16,000 Hz, 4,096-byte DMA buffer. Hardware register readbacks matched the
PaperColor configuration. **32,000 stereo frames in 2,000 ms**, total
open/capture/close **2,325 ms** including 0.25-second startup discard.

| Interleaved application slot | Min / max | Mean | Centered RMS | Clipped |
| --- | --- | --- | --- | --- |
| 0 | -184 / 224 | 3.477 | 41.855 | 0 |
| 1 | -2 / 1 | -0.351 | 0.496 | 0 |

ADC/I2S were closed before numerical analysis; amp stayed off, original rail
level was restored, and both raw arrays were zeroed before return.
Only the table's aggregate numerical data left the device. Known stimulus
contrast/channel identification is still pending.

#### Deliberate-clap capture run 1

After the user signalled readiness for gentle repeated claps at arm's length,
ran the same direct fixture command into
`build/test-results/microphone-20261216-stimulus-run1/`, appending
`capture(reference=...)` with only the saved quiet numerical summary as
runtime input. No raw baseline/audio was supplied or retained.

Exit **0**, **32,000 frames / 2,000 ms**, total active **2,324 ms**.
The numerical contrast assertions passed; responsive application slot **0**:

| Interleaved application slot | Min / max | Mean | Centered RMS | Clipped |
| --- | --- | --- | --- | --- |
| 0 | -11,367 / 16,016 | 3.551 | 787.207 | 0 |
| 1 | -2 / 1 | -0.350 | 0.496 | 0 |

Slot 0 RMS increased about **18.8×**, exceeding the required **3×** quiet
contrast; it is nonconstant and not clipped. Slot 1 stayed at its unused
noise floor. With the exact-board MIC1-on / MIC2-gain-zero / MIC3/4-off
configuration, this identifies physical microphone input in application
interleaved slot 0 on this exact firmware, without assuming a cross-port
left/right naming convention.
ADC/I2S closed before analysis, amp remained off, original rail restored,
and raw arrays were zeroed before return. Only numerical summaries left the
board. User confirmation of actually supplying the deliberate stimulus and
the final independent idle/source probe remain before task closure.

The user explicitly confirmed supplying the deliberate claps. Final independent
resume-only probe passed: correct unique ID, GPIO45/GPIO46 **0 / 0**, no audio
rail/clock leases, BLE/Wi-Fi inactive, display/SD closed, and installed shared
driver SHA-256 exactly matching the verified source. Serial port released.
Independent host checks of both numerical JSON summaries passed the actual
frame/rate/duration/output-shape/zero-clipping thresholds; slot 0 contrast was
**18.81×**. Final focused Ruff/format/scoped ty and `git diff --check` passed.

| Microphone acceptance | Result |
| --- | --- |
| Known approved acoustic stimulus | Passed; actual user-confirmed deliberate claps |
| Bounded privacy-preserving capture | Passed; 2.325 / 2.324 seconds active, RAM only, raw arrays zeroed |
| Configured sample format/rate | Passed; native RX repr, codec readbacks, 32,000 stereo frames / 2 seconds |
| Physical input / application-slot mapping | Passed on this firmware; MIC1 in slot 0, slot 1 unused noise floor |
| Nonconstant / clipping-aware contrast | Passed; 18.81× centered RMS, zero clipped samples |
| Shared ownership / failure cleanup | Passed; two actual-device RX lifecycle cases |
| Existing speaker behavior | Passed; three regression cases plus actual listening/B events |
| AEC / full duplex / analog bandwidth | Not qualified or claimed |

The verified 64,152-byte source-only ROMFS remains installed; no firmware
rebuild/flash, writable-filesystem audio, audio export, code push or remote
Beads sync occurred.

### Grove sensor qualification, 2026-12-16

Task `m5paco-b5l.25`, starting from repository HEAD `da3841c`.
The owner initially measured **2.94 V** across unloaded Grove VCC/GND with the
PaperColor USB-powered and the sensor disconnected. A resume-only probe of
the explicitly selected PaperColor (unique ID `441bf6c1333c`) returned M5PM1
power configuration **0x17**, BOOST **False**, raw power-source bits **5**.
No supply-control write occurred. The official M5PM1 guide describes this
control as Grove 5 V output direction, not a selectable 3.3 V regulator.
The unloaded off-state reading was not accepted as a regulated sensor supply.

After clarification, the owner reported **3.3 V** from another board's labelled
3V3 output and confirmed the independent-supply wiring: sensor VCC from that
source, common grounds, yellow/GPIO4 SDA, white/GPIO5 SCL, and Grove VCC/red,
sensor VL and INT disconnected. BOOST must stay off; only ambient/color
conversion is in scope. No proximity/gesture emitter or 5 V test is approved
by this setup. The first claim attempt failed with
`issue not claimable: status blocked`; after the fixture prerequisite was
resolved, the issue was explicitly reopened, readiness rechecked and claimed.

#### Grove probe 1 — no sensor response at 400 kHz

```sh
mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec \
  "import machine; assert machine.unique_id().hex() == '441bf6c1333c'; import papercolor; from papercolor_grove import Grove; p=papercolor.power(); assert not p.is_grove_power_enabled(); g=Grove(p); g.open(); print(g.i2c); print('bus deinit available', hasattr(g.i2c,'deinit')); print('external addresses', [hex(a) for a in g.i2c.scan()]); print('sensor ID', g.i2c.readfrom_mem(0x39,0x92,1).hex()); g.close(); assert not p.is_grove_power_enabled(); print('Grove probe cleanup passed')"
```

Exit **1**, expected address `0x39` / ID `0xAB`, actual:

```text
I2C(1, scl=5, sda=4, freq=400000, timeout=50000)
bus deinit available True
external addresses []
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
OSError: [Errno 19] ENODEV
```

Log: `build/test-results/grove-20261216-probe1/console.log`.
The one-line probe aborted before its close, so a separate targeted
resume-only cleanup ran immediately:
`g.close(); assert not p.is_grove_power_enabled(); import sys;
print(sys.implementation); print('Probe cleanup complete; BOOST remains off')`.
Exit **0**, confirmed cleanup and runtime
`M5STACK_PAPERCOLOR`, MicroPython **1.30.0-preview**, ESP32-S3R8.
Cleanup log is retained alongside the failure. No sensor register was written.
The next focused fixture uses 100 kHz and guaranteed `finally` cleanup,
without enabling Grove power or changing firmware/ROMFS.

#### Grove run 1 — unsupported reinitialization API

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/grove-20261216-run1 \
  /home/jos/mypython/m5-paper-color/tests/grove.py
```

Ruff/format/scoped ty passed before invocation. Exit **1**; console and
`_results.json` agree: one case attempted, **0 passed / 1 error**, none ignored.
The fixture's `grove.i2c.init(freq=100000)` call failed before the external
scan or any sensor register write:

```text
Traceback (most recent call last):
  File "/lib/unittest.py", line 359, in run_one
  File "<stdin>", line 23, in test_external_color_and_internal_bus
OSError: I2C operation not supported
```

The fixture's `finally` close and unchanged-PMIC-state assertion completed.
Corrected the fixture to supply the standard supported
`I2C(1, freq=100000)` constructor through Grove's existing factory injection,
instead of calling an unsupported reinitialization method. Production bus
defaults are unchanged. Keep this failure evidence; it is not sensor coverage.

#### Grove run 2 — no sensor response at 100 kHz

Same exact single-board command/selection, separate result directory
`build/test-results/grove-20261216-run2`, after focused checks passed.
Exit **1**; console and `_results.json`: one case, **0 passed / 1 failure**,
no errors/ignored tests:

```text
external bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
external addresses []
Traceback (most recent call last):
  File "/lib/unittest.py", line 359, in run_one
  File "<stdin>", line 27, in test_external_color_and_internal_bus
AssertionError: APDS-9960 did not acknowledge at 0x39
```

Guaranteed bus close and unchanged-PMIC-state assertion completed. Sensor ID,
conversion and internal SHT40/RTC checks were not reached, so none count as
passes. No sensor register write or Grove power enable occurred.
Official current PaperColor pin map was rechecked: yellow=GPIO4 and
white=GPIO5, matching the pinned external SDA4/SCL5 configuration.
The sensor remains unresponsive at both tested rates; check power at the
module/common ground and physical signal connections before another run.

#### Grove probe 2 — hardware/software I2C comparison

The owner measured **3.29 V directly at the connected sensor VCC/GND** and
reconfirmed common ground and SDA/yellow, SCL/white connections.
Same firmware/ROMFS as above; runtime and unique ID `441bf6c1333c`
were independently checked. Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume run /dev/stdin`,
with a RAM-only diagnostic constructing `I2C(1, freq=100000)`, scanning,
deinitializing, then scanning `SoftI2C(sda=Pin(4), scl=Pin(5),
freq=100000, timeout=50000)`. GPIO4/5 were released to inputs in `finally`;
the complete original PMIC configuration was asserted unchanged.
Log: `build/test-results/grove-20261216-probe2/console.log`.
Exit **0** means the diagnostic completed, not sensor qualification:

```text
original power 0x17 BOOST False
hardware I2C(1, scl=5, sda=4, freq=100000, timeout=50000) []
idle SDA/SCL 1 1
software SoftI2C(scl=5, sda=4, freq=100000) []
pins released; unchanged power 0x17 BOOST False
internal SHT40 (29.411384, 40.53811)
internal RTC (2026, 12, 16, 2, 22, 25, 18, 0)
```

Both controllers found no addresses, versus expected `0x39`. No exception
or sensor configuration write occurred; sensor ID/conversion remain untested.
The internal sensor and RTC reads succeeded independently.

#### Grove run 3 — owner-requested connection retry

Repeated the run 2 single-board command unchanged, using separate
`--result-dir /home/jos/mypython/m5-paper-color/build/test-results/grove-20261216-run3`.
Same firmware, source fixture and board selection. Exit **1**; console and
`_results.json` agree: one case, **0 passed / 1 failure**, no errors/ignored
tests. Expected address `0x39`; actual scan remained empty:

```text
external bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
external addresses []
Traceback (most recent call last):
  File "/lib/unittest.py", line 359, in run_one
  File "<stdin>", line 27, in test_external_color_and_internal_bus
AssertionError: APDS-9960 did not acknowledge at 0x39
```

Guaranteed close and unchanged-PMIC-state assertion completed without error.
No sensor configuration write or Grove power enable occurred; ID,
conversion and this fixture's subsequent internal-bus checks were not reached.
Sensor qualification remains blocked on obtaining an external I2C response;
the precise electrical cause is not established by these results.

#### Grove BMP180 probe 1 — substituted sensor also unresponsive

The owner offered a BMP180 and confirmed replacement of the APDS-9960 using
the same external 3.3 V supply/common ground, SDA/yellow and SCL/white, with
Grove VCC/red disconnected. Task `.25` was updated to externally powered
3.3 V I2C qualification; the APDS failures above remain historical evidence.
Readiness was rechecked before an atomic claim.

Same board/firmware/ROMFS as above, unique ID checked before opening the bus.
Command: `mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0
resume run /dev/stdin`, using `Grove(power, i2c_factory=lambda:
I2C(1, freq=100000))`, scan and conditional chip-ID read at `0x77:0xD0`.
Expected address `0x77`, chip ID `0x55`; exit **1**, actual:

```text
bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
addresses []
closed; unchanged power 0x17 BOOST False
Traceback (most recent call last):
  File "<stdin>", line 15, in <module>
AssertionError: BMP180 did not acknowledge at 0x77
```

Log: `build/test-results/grove-20261216-bmp180-probe1/console.log`.
The chip-ID read and temperature/pressure conversions were not reached.
Guaranteed close and full PMIC-state comparison passed; no sensor register
or Grove supply-control write occurred.

#### Grove BMP180 probe 2 — crossed-signal diagnostic

Same board/firmware/ROMFS and targeted `mpremote ... resume run /dev/stdin`
command as BMP180 probe 1. A diagnostic-only `SoftI2C(sda=Pin(5),
scl=Pin(4), freq=100000, timeout=50000)` checked for crossed signal leads.
This does not change the documented production mapping, SDA4/SCL5.
Exit **0**, log
`build/test-results/grove-20261216-bmp180-probe2/console.log`:

```text
crossed-signal diagnostic SoftI2C(scl=4, sda=5, freq=100000) []
pins released; unchanged power 0x17 BOOST False
```

No addresses responded, including expected `0x77`; a completed diagnostic is
not a sensor pass. The conditional ID read was not reached, no conversion was
started, no sensor/supply-control register was written, and both pins were
released to inputs in `finally`. The common fixture path remains suspect,
but a specific wiring/cable/module fault has not been established.

#### Grove BMP180 probe 3 — owner switched physical signal leads

The owner switched the physical SDA/SCL leads and requested another retry.
Reopened `.25`, rechecked readiness and atomically claimed it. Repeated the
BMP180 probe 1 command/source on the same board/firmware/ROMFS, retaining the
documented hardware mapping `I2C(1, freq=100000)`, SDA4/SCL5.
Exit **1**, log
`build/test-results/grove-20261216-bmp180-probe3/console.log`:

```text
bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
addresses []
closed; unchanged power 0x17 BOOST False
Traceback (most recent call last):
  File "<stdin>", line 15, in <module>
AssertionError: BMP180 did not acknowledge at 0x77
```

Expected address `0x77`; no addresses responded. Chip ID and conversions were
not reached. Guaranteed cleanup and complete unchanged-PMIC-state comparison
passed; no sensor or Grove supply-control register was written.

#### Grove BMP180 powered probe 1 — discovery passed

The owner explicitly requested power enable and confirmed the breakout is
5 V-input rated, the external 3.3 V supply is disconnected, and Grove red is
connected to the breakout power input. This replaces the earlier external
supply fixture configuration; it is not permission to power the APDS from 5 V.
Reopened `.25`, rechecked readiness and atomically claimed it.

Same board/firmware/ROMFS as above. Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume run /dev/stdin`.
Used `Grove(power, i2c_factory=lambda: I2C(1, freq=100000))`,
`open(power_on=True, fixture=...)`, 100 ms settling time, scan and chip-ID
read at `0x77:0xD0`; `finally` closed Grove and asserted the complete PMIC
configuration restored and BOOST off. Exit **0**, actual:

```text
Grove power ON; config 0x1f
bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
addresses ['0x77']
BMP180 ID 0x55
closed; unchanged power 0x17 BOOST False
```

Log: `build/test-results/grove-20261216-bmp180-powered-probe1/console.log`.
Discovery and chip identity passed; no temperature/pressure conversion was
attempted. No supply voltage was measured, so this is not `.28` multimeter
qualification. The precise cause of earlier no-response attempts remains
unproven; those attempts did not establish sensor-end power on the BMP180.

#### Grove BMP180 conversion run 1 — passed

Same installed firmware/ROMFS, unchanged throughout these Grove tests;
MicroPython 1.30.0-preview, `M5STACK_PAPERCOLOR`, ESP32-S3R8, unique ID
`441bf6c1333c`. Fixture source SHA-256:
`9549112e74ab27906f73de8618d0791806589354f7e4725623d7b02f3a08d4fb`.
Ruff format/check and scoped ty passed before execution.
Only the approved 5 V-input BMP180 breakout was connected; the external
3.3 V supply and APDS were disconnected. No firmware/ROMFS deployment.

```sh
cd lib/micropython/tests
/home/jos/mypython/m5-paper-color/.venv/bin/python -u run-tests.py \
  --trace-output --test-instance port:/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 \
  --jobs 1 \
  --result-dir /home/jos/mypython/m5-paper-color/build/test-results/grove-20261216-bmp180-run1 \
  /home/jos/mypython/m5-paper-color/tests/grove.py
```

Exit **0**; console and `_results.json` agree: one file, **2 individual cases
passed**, no failures/errors/skips/ignored tests. One case checks the Bosch
compensation example (raw 27898 / 23843 -> 15.0 C / 69964 Pa); the other
executes actual hardware conversions and cleanup:

```text
external bus I2C(1, scl=5, sda=4, freq=100000, timeout=50000)
external addresses ['0x77']
BMP180 ID 0x55
BMP180 raw temperature/pressure 26266 42890
BMP180 temperature C / pressure Pa 21.5 100833
Grove closed; original PMIC config 0x17 BOOST off
internal SHT40 temperature/humidity 26.976044 41.49752
internal RTC (2026, 12, 16, 2, 22, 42, 39, 0)
```

Temperature command `0x2E` and pressure command `0x34` (oversampling zero)
each waited 5 ms, then required the conversion-active bit clear before
reading data. Compensation uses the actual EEPROM coefficients and a
test-local adaptation of the MIT driver at
[`d9f8bc3`](https://github.com/robert-hh/BMP085_BMP180/blob/d9f8bc30dcea89c20390a8fb90b13893284a8389/bmp085.py),
with its license retained. This is a focused integration fixture, not a new
production accessory driver. Sensor identity, fresh conversions, operating
ranges, internal I2C transactions and full PMIC restoration passed. The
wrapper released its owned bus without error.

This qualifies only this approved powered breakout on the documented Grove
bus. It does not qualify the APDS, an externally powered 3.3 V-only module,
absolute measurement accuracy, unloaded 5 V voltage or load regulation.
The owner then confirmed the BMP180/Grove fixture safely disconnected.

#### Grove final idle check — passed

Independent `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume run /dev/stdin`
probe, same firmware/ROMFS, exit **0**. Runtime/build and unique ID were
rechecked. Asserted full PMIC config `0x17` and BOOST off, reopened I2C1 at
100 kHz, required an empty scan after physical disconnection, deinitialized
the bus in `finally`, then reasserted the PMIC state. Actual:

```text
disconnected external bus []
external bus reopened/deinitialized; PMIC 0x17; BOOST off
```

Log: `build/test-results/grove-20261216-final-idle/console.log`.
The fixture source hash remained unchanged from the passing run, and
`git diff --check` passed. No device file, firmware or ROMFS change was needed.

### Peripheral-aware sleep and wake, 2026-12-16

Task `m5paco-b5l.16`, starting at `7f773b0`. All recorded implementation
dependencies were closed; readiness was checked before atomic claim.
Existing approval covers timed ESP deep sleep, RTC IRQ/PYG2 and button wake,
not PMIC power removal. Owner additionally approved a temporary guarded
`main.py`, preserving/restoring any previous file, and confirmed the approved
SD card inserted and availability for Button B.

#### Sleep preflight — completed, unexpected active display

Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume run /dev/stdin`,
read-only diagnostic, log
`build/test-results/sleep-20261216-preflight/console.log`, exit **0**.
Same installed firmware/ROMFS as the Grove qualification; runtime checked
as MicroPython 1.30.0-preview, `M5STACK_PAPERCOLOR`, ESP32-S3R8, unique ID
`441bf6c1333c`.

```text
root files ['rom', 'boot.py', 'lib', 'play.py']
RTC retained bytes 0
PMIC config 0x17
PMIC RTC route [('0x10', '09'), ('0x14', '00'), ('0x16', '00'), ('0x18', '00'), ('0x19', '00')]
RX8130 time (2026, 12, 16, 2, 23, 1, 0, 0) flags 0x25
RX8130 alarm/control 808112 042500
native display/SD open True False
audio rail/amp 0 0
```

No sleep, RTC/PMIC configuration write or boot modification occurred.
No `main.py` exists and retained RTC RAM is empty. The unexpectedly open
native display must be checked for physical BUSY before any reset/deployment;
the preflight does not count as wake coverage.

Initial host validation stopped at lint findings before running unit tests.
The existing PMIC/RTC/SD modules have legacy UP031/BLE001 findings; newly
added cleanup diagnostics and import spacing are being corrected separately.
No host or hardware sleep test is reported passing yet.

#### Sleep preflight 2 and initial host checks

The same targeted resume-only connection ran
`exec "import ed2208_native as n; print('display open/busy', n.is_open(),
n.busy() if n.is_open() else False); import papercolor; p=papercolor.power();
print('PMIC GPIO output', hex(p.i2c.readfrom_mem(p.addr, 0x11, 1)[0]))"`.
Exit **0**, actual `display open/busy True False`, GPIO output `0x1`.
Log: `build/test-results/sleep-20261216-preflight2/console.log`.
The panel is physically idle; no power was cut. Separate `resume fs cp`
commands preserved existing `boot.py` and `play.py` in the session workspace;
both succeeded. Boot contains only the default commented setup; play is an
explicit display example, not imported at boot. Neither file was modified.

Focused CPython unittest execution passed **38 cases** across sleep, SD,
M5PM1 and RX8130 tests. Scoped ty initially failed three wake-API overload
checks: installed stubs require positional boolean levels. Calls were changed
to the equivalent native-supported positional form, not suppressed or cast.
These host checks are not deep-sleep/wake hardware coverage.

After correcting native-call signatures, all **38 focused host cases** and
scoped ty passed. Strict Ruff passed for the new sleep module, new hardware
fixture and touched host tests; legacy M5PM1/RX8130/SD lint passed with only
their pre-existing UP031/BLE001 categories excluded. Required formatting and
import ordering were applied. No new lint diagnostic is being waived.

The first host ROMFS build accidentally included four CPython `__pycache__`
files produced by host imports; it was **not deployed**. Those specific
generated files and the unused image were removed. The clean source-only
image `build/sleep-16.romfs` is **68092 bytes**, SHA-256
`5ac9fd4274a770db41ea25a90070f03d1ca48f5ae7c2bc000ea39a0f1dc2f6f3`.
Guarded hardware fixture `tests/sleep_wake.py` SHA-256:
`dc301c4c3843c2d5798476c8388b20762a82770067ce778dea935e61501cd986`.
Subsequent host tests must disable bytecode-cache writes.

#### Sleep deployment preflight — passed

Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec
"import ed2208_native as n; assert not n.is_open() or not n.busy();
n.close(); print('idle native display closed; no rail write')" + romfs query`.
Exit **0**, log
`build/test-results/sleep-20261216-deploy-preflight/console.log`.
The idle native owner was released without PMIC rail writes.
ROMFS0 was confirmed **1048576 bytes**, with an existing valid image.
Only ROMFS0 is approved for the source update; firmware/partitions, boot.py
and play.py are unchanged. No sleep has occurred.

#### Sleep ROMFS deployment — completed, RTC mask correction required

`mpremote connect /dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0
resume romfs --partition 0 deploy build/sleep-16.romfs` succeeded, then a
targeted `exec` soft reset verified import from `/rom/lib/papercolor_sleep.py`
and installed source SHA-256
`df7ced8f0a2602a96ede2ffd0f7cc135a71f646d64eac53b4bf8d014b11634c9`.
PMIC config remained `0x17`. The approved temporary guarded fixture was
copied to previously absent `/main.py`; original boot.py/play.py unchanged.
All three commands exited **0**; logs:
`build/test-results/sleep-20261216-deploy/{deploy,verify,fixture}.log`.

The owner caught an incorrect incidental `_CLEAR_ALARM` change from `0xB7`
to `0xF7`: bit 6 is reserved, not another event flag. The pinned M5Unified
RX8130 implementation explicitly uses `0xB7` to clear AF while retaining TF.
Restored `0xB7` in source and its test expectations; the temporary `0xF7`
image must be replaced before RTC alarm testing. No RTC alarm write or sleep
has run on that image. W0C flags also make an unqualified read-modify-write
unsafe against events arriving between the read and write.

#### Corrected sleep image — deployed; first verification command failed

The corrected host sources again passed **38 focused tests** and scoped ty.
Source-only `build/sleep-16-fixed.romfs`, **68092 bytes**, SHA-256
`b7e8293fa5003c6815e1b1e8b4f5e17117fc8c52300289c580898c9271c72c9c`,
deployed successfully using the same explicit ROMFS0 command. Firmware was
not changed. Host RX8130 source SHA-256:
`e911ef5201f5b7a31a6841a295d69352e79ba8fbade3dac2e80916afb339756b`.
Logs: `build/test-results/sleep-20261216-deploy-fixed/{deploy,verify}.log`.

The follow-up `exec` tried `assert rx8130._CLEAR_ALARM == 0xB7` and exited
**1** before its hash print:

```text
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AttributeError: 'module' object has no attribute '_CLEAR_ALARM'
```

MicroPython folds underscore-prefixed `const` names out of the module
namespace; this is a bad verification probe, not evidence that the file
was absent. Verify installed source identity instead. No RTC alarm write
or sleep occurred in this failed verification.

The replacement resume-only `exec` hashed `/rom/lib/rx8130.py` and `/main.py`
and asserted the exact host hashes above; it also verified the sleep import
path and empty retained RTC RAM. Exit **0**, log
`build/test-results/sleep-20261216-source-verify/console.log`.
The corrected RX8130 source and guarded fixture are confirmed installed.

#### Timed sleep run 1 — entry completed; USB dropped, wake not yet collected

Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec
"import main; main.start('timer')"`.
Same firmware and corrected ROMFS/source identities above. Deep sleep resets
the USB device, so the upstream single-board runner cannot follow this phase;
the approved guarded startup fixture and standard mpremote perform a two-phase
check instead. No replacement host runner was added.
Log: `build/test-results/sleep-20261216-timer-run1/enter.log`.
Device output before transport loss:

```text
failed unmount: card readable/powered; panel BUSY preserved
physical refresh finished; SD unmounted; audio muted/released
entering timer fallback ms 2000
```

The injected unmount failure preserved a mounted/readable SD card, active
native SD transport and the actual BUSY display rail. A successful retry
finished physical refresh before display close; SD unmounted, speaker native
I2S released without playback/capture, LEDs cleared, Grove closed.
The host exited **1** on USB loss, not a passing wake result. Complete
transport traceback:

```text
Traceback (most recent call last):
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/main.py", line 622, in main
    handler_func(state, args)
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/commands.py", line 500, in do_exec
    _do_execbuffer(state, args.expr[0], args.follow)
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/commands.py", line 489, in _do_execbuffer
    ret, ret_err = state.transport.follow(timeout=None, data_consumer=stdout_write_bytes)
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/transport_serial.py", line 220, in follow
    data = self.read_until(1, b"\x04", timeout=timeout, data_consumer=data_consumer)
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/transport_serial.py", line 158, in read_until
    if self.is_pty or self.serial.inWaiting() > 0:
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/serial/serialutil.py", line 594, in inWaiting
    return self.in_waiting
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/serial/serialposix.py", line 549, in in_waiting
    s = fcntl.ioctl(self.fd, TIOCINQ, TIOCM_zero_str)
OSError: [Errno 5] Input/output error

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "/home/jos/.local/bin/mpremote", line 10, in <module>
    sys.exit(main())
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/main.py", line 644, in main
    do_disconnect(state)
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/commands.py", line 89, in do_disconnect
    state.transport.close()
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/transport_serial.py", line 132, in close
    raise er
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/mpremote/transport_serial.py", line 125, in close
    self.serial.rts = False
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/serial/serialutil.py", line 463, in rts
    self._update_rts_state()
  File "/home/jos/.local/share/uv/tools/mpremote/lib/python3.12/site-packages/serial/serialposix.py", line 708, in _update_rts_state
    fcntl.ioctl(self.fd, TIOCMBIC, TIOCM_RTS_str)
OSError: [Errno 5] Input/output error
```

Only the separate resume-only collection of a valid retained PASS record with
actual reset/wake causes can establish successful wake.

Timed run 1 resume collection used the same explicit port with `resume exec`,
checked unique ID, parsed `machine.RTC().memory()` and required the owner,
mode/status, deep-sleep reset, timer wake, elapsed 1..5 seconds and removal of
the dedicated SD file. Exit **0**, `...timer-run1/resume.log`:
`status=PASS`, `reset=4` (DEEPSLEEP_RESET), `wake=4` (TIMER_WAKE),
`elapsed=3` seconds, `file_created=False`, `rtc_armed=False`,
`module=/rom/lib/papercolor_sleep.py`, PMIC config `23` (`0x17`) and
route `[9,0,0,0,0]` restored. The guarded application automatically remounted
SD, verified the persisted payload byte-for-byte, removed only its test file,
read SHT40 (**22.906464 C / 46.519644% RH**) and blinked/cleared RGB.
**Timed wake and real peripheral cleanup/SD retention passed.**

For subsequent reset phases, installed mpremote's documented
`exec --no-follow` avoids treating an expected USB disappearance as a host
traceback. Its exit status only proves command submission; retained boot
results must still independently establish wake.

#### RTC wake run 1 — submitted

Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec --no-follow
"import main; main.start('rtc')"`.
Submission exit **0**, log `build/test-results/sleep-20261216-rtc-run1/enter.log`.
The guarded fixture snapshots RX8130 and PYG2 state in otherwise empty
application-owned retained RAM before arming next-minute alarm and EXT0 GPIO7,
with a 70000 ms fallback. No PMIC power-removal command is exposed or used.
Wake must be collected independently; submission is not a pass.
Meanwhile the combined dependent display/sleep/SD/PMIC/RTC host suite passed
**51 cases** with bytecode writes disabled.

RTC run 1 resume collection used the same explicit port and `resume exec`;
it required the correct owner/mode, retained PASS status, DEEPSLEEP_RESET,
EXT0_WAKE, a real AF alarm event, restored route and elapsed 1..65 seconds.
Exit **0**, `...rtc-run1/resume.log`: `status=PASS`, `reset=4`, `wake=2`
(EXT0_WAKE), **30 seconds elapsed**, `alarm_fired=True`, `rtc_armed=False`,
original alarm `[128,129,18,4,0]`, original PMIC route `[9,0,0,0,0]` and
config `0x17` restored. The resumed application imported the installed ROMFS
sleep module, read SHT40 (**22.735558 C / 46.420464% RH**) and blinked/cleared
RGB. **RTC IRQ wake passed; the 70-second fallback was not the wake source.**

#### Button wake run 1 — submitted

The owner confirmed readiness to physically press/release B after entry.
Command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec --no-follow
"import main; main.start('button')"`.
Submission exit **0**, log
`build/test-results/sleep-20261216-button-run1/enter.log`.
Uses GPIO9/B EXT0 active-low and a 15000 ms fallback. No RTC alarm was armed;
only an actual EXT0 wake is accepted, never expiration of the fallback.
Physical observation and retained result remain to be collected.

Button run 1 resume collection exited **0**, `...button-run1/resume.log`:
retained `status=PASS`, `reset=4`, `wake=2` (EXT0), **6 seconds elapsed**,
no RTC alarm event, original PMIC route/config restored, ROMFS sleep module
imported, SHT40 read (**22.586022 C / 47.740368% RH**). Device-side button
wake passed rather than the timer fallback.
The owner correctly noted that the subsequent LED-observation question had
not been announced before the test and requested a repeat. Do not invent a
visual observation; retain this run and repeat with clear instructions.

Button run 2 repeated the exact run 1 entry command and unchanged fixture,
using `build/test-results/sleep-20261216-button-run2/enter.log`.
Owner confirmed readiness after being told in advance to wait about five
seconds, press/release B and watch for a brief green LED after wake.
Submission exited **0**; this alone is not wake coverage.

Button run 2 resume collection exited **0**, `...button-run2/resume.log`,
requiring matching owner/mode, retained PASS status, DEEPSLEEP_RESET,
EXT0_WAKE, elapsed <15 seconds and restored RTC/PMIC state.
Actual: **2 seconds**, `reset=4`, `wake=2`, `alarm_fired=False`,
`rtc_armed=False`, PMIC config `0x17`, route `[9,0,0,0,0]`, ROMFS import,
SHT40 **22.746238 C / 48.222936% RH**. Owner confirmed physical B press/release
but **did not see the LED**. Thus physical button wake and automatic app
execution passed; no new visible-LED success is claimed.

#### Interrupted RTC preparation run 1 — submitted

Using the same explicit port, `resume exec --no-follow` loaded the guarded
fixture, saved fresh alarm/PYG2 snapshots with `status=PREPARING` and
`rtc_armed=True`, configured RTC wake and a next-minute alarm, then after
200 ms called **ESP `machine.reset()`**, not an M5PM1 shutdown/reset command.
Submission exited **0**; exact expression/log retained in
`build/test-results/sleep-20261216-interrupted-run1/enter.log` and the session
tool history. Expected boot result is a reported interrupted preparation,
restored alarm/PYG2 state and working USB/I2C, not a sleep PASS.

Interrupted run 1 resume collection exited **0**,
`...interrupted-run1/resume.log`: expected retained `status=ERROR`,
`error='interrupted sleep preparation'`, `rtc_armed=False`, actual current
reset cause **2** (not deep sleep). Explicit assertions verified alarm and
PYG2 snapshots restored byte-for-byte, PMIC config `0x17`, and live internal
SHT40 (**24.6128 C / 45.750972% RH**). USB remained accessible.
This is a passing **failure-recovery check**, not a passing sleep/wake run.
Older `reset/wake/elapsed` fields inherited in this deliberately interrupted
journal are not evidence of this reset; the collector used the actual
`machine.reset_cause()` and explicit expected ERROR state.

The owner clarified that the original 200 ms green indication was too brief.
The unchanged wake tests above remain valid, but visual indication is being
changed to **both LEDs steady green at component 16 for 2000 ms**, followed
by clear and original rail restoration. No faster flash sequence is used.

The revised fixture passed strict Ruff/scoped ty; the combined host suite
passed **52 cases**, now including rollback after a partial PYG2 write
failure. Final fixture SHA-256:
`40f6cefcbec168840c22c200c9f4c66b4c2e415dae9d1c41f04fb1bf6aed5412`.
After preserving the interrupted-run evidence, a targeted resume-only command
verified the prior owned `/main.py` hash, expected ERROR journal and absence
of armed RTC/test file, then cleared only this fixture's retained RAM.
It exited **0**; copying the revised fixture over its identified temporary
file also exited **0**. Logs:
`build/test-results/sleep-20261216-indicator-install/{preflight,copy}.log`.
No ROMFS or firmware change was needed for this test-only indication change.

#### Clearer wake indication — device timing passed

After the owner confirmed readiness to watch, a targeted `mpremote ... exec`
soft reset verified the final fixture hash above and empty retained RAM,
then directly called the same `main.indicate_wake(power)` used by resumed
application code. Exit **0**, log
`build/test-results/sleep-20261216-indicator-run1/console.log`:

```text
steady green duration ms 2000
both LEDs cleared; original PMIC config 0x17
```

Required measured interval was **2000..2500 ms**, with both LEDs at steady
green component 16 and exact PMIC restoration after clear. No button or
sleep was involved in this isolated indication check. Visual confirmation
is collected separately; timing alone does not establish visibility.

The owner then confirmed **both green LEDs were clearly visible**.
The final indication is accepted as steady and long enough; the original
200 ms indication remains recorded as inadequate, not silently counted as
an observed success.

#### Sleep fixture removal and final host checks

The final targeted resume-only command verified unique ID, exact owned
`/main.py` hash and empty retained RTC RAM, then native
`fs rm :main.py` removed **only** the temporary startup fixture.
Exit **0**, `build/test-results/sleep-20261216-cleanup/remove.log`.
Original boot.py/play.py were never replaced. Preserved original hashes:
boot `16f5b4bcb120e9a032242b47967e649a0cc577b41939e81ef7d4b4da181bd17f`,
play `5ea02e2077769833a77faba92441fff2600d9b389b156f906757f72b58c20d17`.

Final formatting check passed for nine changed Python files; strict Ruff
passed for the new sleep module, hardware fixture and touched host tests;
legacy PMIC/RTC/SD modules passed with the documented existing UP031/BLE001
exclusions only. Scoped ty, all **52 focused host cases**, and
`git diff --check` passed. No skips or host failures remain in this selection.
The installed corrected source-only ROMFS remains persistent; no firmware
flash, PMIC power removal, IR transmission or microphone capture occurred.

#### Final idle probe 1 — failed assertion, not accepted

A targeted `mpremote ... exec` soft reset checked startup hashes, absence of
the temporary main, empty retained RAM, restored PMIC/alarm fields and idle
display/SD/audio. Exit **1**; log
`build/test-results/sleep-20261216-final-idle/console.log`.
It printed the correct runtime/build, then:

```text
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AssertionError:
```

The one-line collector did not label its assertions, so the failing field is
not yet localized. This probe is not a pass; inspect only the specific
expected state/hash fields before any corrective action.

The labeled read-only diagnostic exited **0**,
`build/test-results/sleep-20261216-final-diagnostic/console.log`.
Startup hashes matched, temporary main was absent, retained RAM empty,
PMIC config `0x17`, RTC flags `0x25`, alarm fields `808112/04/00`,
display/SD closed and audio GPIO45/46 both zero. The failing comparison was
the **whole** PMIC GPIO-mode snapshot: route bytes now `0000000000` instead
of `0900000000` after the final soft reset. Only unrelated PYG0/PYG3 direction
bits differ; every PYG2-owned mode/pull/function/wake/edge field is restored.
The sleep API deliberately restores only its owned fields. Do not force
unrelated peripheral directions back to an earlier snapshot merely to satisfy
an over-broad collector. Final verification must check the documented PYG2
masks, while retaining this whole-register difference explicitly.

Final idle probe 2 used the same explicit port, `resume run /dev/stdin` and
labeled assertions for each owned-field invariant. Exit **0**, log
`build/test-results/sleep-20261216-final-idle2/console.log`:

```text
startup hashes unchanged; temporary main absent; RTC retained RAM empty
owned PYG2 fields and RTC alarm restored; PMIC config 0x17
native display/SD closed; audio rail/amp off; ROMFS imports persist
RTC flags 0x25 clock (2026, 12, 16, 2, 23, 24, 1, 0)
```

Final acceptance: timed, RTC-alarm and physical button wakes resumed actual
ROMFS application code; SD payload survived sleep, panel completion preceded
close, failed unmount retained a usable card, interrupted RTC setup reported
its cause and restored owned state. Final steady-green indication was measured
at 2000 ms and visually confirmed. Baseline boot/play files are unchanged,
the temporary main and retained journal are gone, and the original alarm and
PYG2 fields are restored. The later unrelated PYG0/PYG3 direction difference
above remains recorded, not silently rewritten or claimed unchanged.
No PMIC power-removal, current-consumption or optional frontend sleep
qualification is claimed.

### Baseline ROMFS bundle qualification, 2026-12-16

Task `m5paco-b5l.17`, starting at `415c833`; prerequisites were closed,
readiness rechecked and ownership atomically claimed. Optional GUI/IR features
are outside this baseline. Firmware remains the previously verified native
image; updates here replace ROMFS only, never firmware or writable storage.

Preflight command: `mpremote connect
/dev/serial/by-path/pci-0000:00:14.0-usb-0:2:1.0 resume exec` with an explicit
unique-ID check, idle native-client assertions, installed sleep source hash,
real SHT40/RTC reads and PMIC config. Exit **0**, log
`build/test-results/bundle-20261216-preflight/console.log`.
MicroPython 1.30.0-preview, `M5STACK_PAPERCOLOR`, ESP32-S3R8,
unique ID `441bf6c1333c`; prior qualified ROMFS A is the 68092-byte
`build/sleep-16-fixed.romfs`, SHA-256
`b7e8293fa5003c6815e1b1e8b4f5e17117fc8c52300289c580898c9271c72c9c`.
Installed sleep source SHA matched
`df7ced8f0a2602a96ede2ffd0f7cc135a71f646d64eac53b4bf8d014b11634c9`.
Actual SHT40 **23.05066 C / 46.81338% RH**, RTC
`(2026,12,16,2,23,29,23,0)`, PMIC config `0x17`.
Both native display and SD were closed before the regression worker.

Upstream regression: exit **0**, **975 passed / 0 failed / 85 skipped**,
27073 individual testcases reported (skips are not passes). Console and
`_results.json` preserved under `build/test-results/bundle-20261216-upstream-run1/`.
Command from `lib/micropython/tests`:
`.venv/bin/python -u run-tests.py --test-instance port:PORT --jobs 1
--result-dir ROOT/build/test-results/bundle-20261216-upstream-run1
--exclude '(extmod/machine_(i2s_rate|spi_rate|uart.*|pulse|mem_backup.*)|ports/esp32/(esp32_rmt|partition_ota))\.py$'`,
using the absolute repository host interpreter, root and preflight port above.
Checkout `52a96d352d6e8ff8a50bca72203e54b404bf6bbe`, CPython 3.12.15,
PySerial 3.5. Default platform-selected suite, existing reviewed nine hardware
exclusions unchanged; no network/multi/performance/host-only suites added.
The existing documented RAM-VFS, internal ESP RTC and test-NVS side effects
apply. One board/one serial worker; no concurrent board access or multi-tests.

Initial development checks: Ruff rejected synchronous `open` inside the new
async MicroPython example/fixture (`ASYNC230`, two diagnostics); these exact
sites now explain the target's synchronous VFS, not a nonexistent async API.
An initial `ty check romfs/record_sample.py tests/bundle.py` had 12 unresolved
imports because it omitted the ROMFS library/root and MicroPython unittest
search paths; this is not recorded as a typing pass. Recipe dry-runs succeeded.

Corrected host checks: **56 focused unittest cases passed**, including four
new recording cases (physical-event path boundary mocked on host, file failure,
no-input timeout and cancellation). `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python
-m unittest tests/host/test_record_sample.py tests/host/test_papercolor_display.py
tests/host/test_papercolor_sleep.py tests/host/test_papercolor_sd.py
tests/host/test_m5pm1.py tests/host/test_rx8130.py`, exit 0.
Ruff format/check passed on the three new Python files. Scoped
`ty check --extra-search-path romfs/lib --extra-search-path romfs
--extra-search-path upstream/micropython/micropython-lib/python-stdlib/unittest
romfs/record_sample.py tests/bundle.py` passed, exit 0.

Post-upstream board check and `romfs query`, exit **0**, log
`build/test-results/bundle-20261216-post-upstream/console.log`:
explicit unique ID matched, native display/SD idle, no `/main.py`,
original `/boot.py` SHA-256
`16f5b4bcb120e9a032242b47967e649a0cc577b41939e81ef7d4b4da181bd17f`
and `/play.py`
`5ea02e2077769833a77faba92441fff2600d9b389b156f906757f72b58c20d17`
unchanged. ROMFS0 is 1048576 bytes.

Clean host build B: `mpremote romfs --no-mpy --output
build/bundle-17.romfs build romfs`, exit **0**, **76074 bytes**, SHA-256
`07fff8342dc606c7c18855b296eeef2fef827ce744bceee1e3dae082ed830edc`.
The emitted tree contains source drivers, both examples and source/license
notices; no host cache or optional GUI/IR modules.
`record_sample.py` SHA-256
`9ba0b15e2975f2abfa0980573110db37efe83e2bb7cdb9e36be1466cac55c98d`;
`SOURCES.txt`
`846af3f94e9443d097a7bfbadc37001c3cfbb8d112738d06077a8a614a2d1983`.

Explicit ROMFS0 deployment of image B, exit **0**, log
`build/test-results/bundle-20261216-deploy/console.log`. Independent
post-soft-reset installed verification, exit **0**, log
`build/test-results/bundle-20261216-installed/console.log`:
all 13 packaged drivers imported from `/rom/lib/`, new example from `/rom/`,
installed example/notice hashes exactly matched the host sources above.
Actual SHT40 **23.029296 C / 46.92401% RH**; external RTC
`(2026,12,16,2,23,35,47,0)`, PMIC config `0x17`. No startup application
was installed; both original writable root hashes remained unchanged.
This verifies the functional A-to-B ROMFS replacement without firmware flash,
in addition to the earlier independently qualified speaker/mic/sleep updates.

Physical-readiness form returned **user unavailable**, not approval/readiness
for an observed button run. The subsequent attempt was explicitly intended
as **software input only**, not physical qualification:
from `lib/micropython/tests`, host interpreter above,
`run-tests.py --trace-output --test-instance port:PORT --jobs 1
--result-dir ROOT/build/test-results/bundle-20261216-software-input-run1
--begin ROOT/build/bundle-17-software-input.py ROOT/tests/bundle.py`.
Exit **1**, structured result **0 passed / 1 failed / 0 skipped**;
console, JSON and failure files retained in that directory.

Expected: prologue prints `SOFTWARE PRESS INJECTION: not physical-button
qualification`, queues a software event while native display BUSY/SD mounted,
and integration completes. Actual: that marker was absent. The native
44.1 kHz stereo I2S output was allocated while display BUSY/SD mounted,
muted and released, but a later event saved after BUSY ended:
`sample saved; panel BUSY at button event: False`. Event provenance was not
established, so it is counted as neither successful software injection nor
physical-button proof. The test rejected the timing and ran its cleanup.
Traceback:

```text
File "/lib/unittest.py", line 359, in run_one
File "<stdin>", line 103, in test_interactive_sample_with_shared_resources
File "asyncio/core.py", line 1, in run
File "asyncio/core.py", line 1, in run_until_complete
File "asyncio/core.py", line 1, in run_until_complete
File "<stdin>", line 61, in exercise
AssertionError: physical B press did not occur during refresh
Ran 1 tests
FAILED (failures=1, errors=0)
```

Physical B during-refresh acceptance remains **unverified**; unavailable
human readiness must not be replaced with synthetic evidence.

Independent post-failure safe-state probe: exit **0**, log
`build/test-results/bundle-20261216-after-failure/console.log`;
native display/SD both closed, GPIO45/46 both 0, PMIC config `0x17`.
Runner-source inspection established that `--begin` is inserted in the
**compiled-module import hook** (`test_utils.py`), not ordinary source
execution; the first command omitted `--via-mpy`. That invocation is retained
as a failure, not retroactively called a successful software-input test.

Corrected software-only run: same command plus `--via-mpy`, new result
directory `build/test-results/bundle-20261216-software-input-run2/`,
exit **0**, console and JSON both **1 passed / 0 failed / 0 skipped**,
no ignored cases. Pinned compiler
`MicroPython 52a96d352d; mpy v6.3` was already present, not installed.
Both explicit software-injection markers appeared. Actual SHT40/RTC CSV
`2026-12-16T23:38:57,23.04,46.70` was appended while panel BUSY, independently
read back exactly after display/SD cleanup, then only the dedicated test file
was removed. Real native I2S TX was opened muted while display BUSY/SD mounted,
then released with GPIO45 restored and GPIO46 off; no PCM or capture occurred.
This validates the new application's resource/data path, **not physical input**.

Post-update upstream recipe attempts:
`just test-upstream PORT bundle-20261216-upstream-run2` (background), then
`just test-upstream PORT bundle-20261216-upstream-run3` (foreground), both
exited **1** before opening the board. Outer `*-launcher.log` files were
empty, but each per-run **console.log** records the actual startup error:

```text
error: The lockfile at `uv.lock` needs to be updated, but `--locked` was provided.
hint: To update the lockfile, run `uv lock`.
```

No `_results.json` and no tests executed in either attempt. `just --version`
(1.58.0), recipe dry-run/show and an independent `just --command printf`
probe succeeded. The existing recipes' `uv run --locked` prerequisite is
unmet in this checkout; neither manifests/lockfile nor dependencies were
changed to hide it. Subsequent hardware verification uses the already tested
`.venv/bin/python` directly, not a purported successful recipe run.

Post-update direct upstream run: same explicit interpreter/port/filter as run 1,
new directory `build/test-results/bundle-20261216-upstream-run4/`,
exit **0**. Console and JSON agree: **975 passed / 0 failed / 85 skipped**,
27073 individual testcases, no ignored cases. This time the installed image is
bundle B; both before/after update regression results are retained.

Final independent hardware check, exit **0**, log
`build/test-results/bundle-20261216-final/console.log`: display/SD native owners
closed before/after an independent SD mount/check/unmount; dedicated test log
absent; GPIO45/46 both 0; PMIC config `0x17`; original alarm
`80 81 12 04 00`, startup-file hashes and empty retained RTC RAM preserved.
SHT40 **22.615394 C / 47.482872% RH**, external RTC
`(2026,12,16,2,23,47,51,0)`. Installed sleep source still has the exact
previously device-qualified `.16` hash; no fresh deep-sleep run is claimed
for B. No temporary startup file, firmware flash or PMIC power removal here.
The software-only prologue is retained with run 2 as `software-input.py`;
it is never packaged in ROMFS or enabled by the interactive test recipe.

Verified bundle/example components are suitable for an atomic implementation
commit, but **`.17` must remain blocked, not closed**: owner-coordinated
physical B during refresh is still missing, and `uv run --locked` recipe
startup has its separately recorded pre-existing lockfile prerequisite.
Optional GUI `.23` remains dependent on `.17`; IR and unloaded Grove voltage
are not promoted to passing coverage.

Final legacy-module lint initially failed on the RGB module's `I001` import
spacing. Checking the **unchanged HEAD version** through Ruff's stdin mode
reported the same diagnostic; it predates this task. It is not silently
called strict-clean or fixed as unrelated behavior. New files remain strict
Ruff-clean; the legacy check additionally excludes this specific RGB `I001`
alongside the previously documented `UP031`/`BLE001` baseline.
