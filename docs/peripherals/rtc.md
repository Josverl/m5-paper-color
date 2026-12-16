# RX8130CE real-time clock

## Hardware and documents

Address **0x32** on the GPIO2/3 internal I2C bus. RTC IRQ is routed to ESP GPIO7
and M5PM1 PYG2 for power-controller wake.

- [Epson product and download index](https://www.epsondevice.com/crystal/en/products/rtc/rx8130ce.html).
- [English application manual](https://download.epsondevice.com/td/pdf/app/RX8130CE_en.pdf).
- [English brief](https://download.epsondevice.com/td/pdf/brief/RX8130CE_en.pdf).
- [PaperColor power/wake examples](https://docs.m5stack.com/en/arduino/papercolor/m5pm1).

## Existing implementations

| Implementation | Sources | Assessment |
| --- | --- | --- |
| `easytarget/rx8130ce-micropython` | [Codeberg original](https://codeberg.org/easytarget/rx8130ce-micropython), [local Python file](../../upstream/codeberg/rx8130ce-micropython/rx8130ce.py) | BSD-3-Clause; broad pure-Python register, date/time, alarm, timer and backup functionality |
| M5Unified `RX8130_Class` | [GitHub original](https://github.com/m5stack/M5Unified/blob/master/src/utility/rtc/RX8130_Class.inl), [local implementation](../../upstream/m5stack/M5Unified/src/utility/rtc/RX8130_Class.inl) | C++ exact-chip reference, integrated into board support |

The Codeberg driver originated in a Tab5 project. Reusing the same RTC chip
does not make the example board's GPIOs or battery settings appropriate here.

Source caveats at the pinned revision:

- The class is named **`RX8130`**, despite README references to `RX8130CE`.
- The module uses bare `const(...)` without an explicit
  `from micropython import const`. Check importability on the intended
  interpreter before treating it as drop-in.
- Check constructor side effects and any reset/battery configuration before
  creating an object on a board whose clock already contains useful time.

These are observations, not changes made to the upstream submodule.

The ROMFS `rx8130` driver extracts the necessary BCD conversion and alarm
sequence without constructor writes or backup-power changes:

```python
import papercolor
from rx8130 import RX8130

clock = RX8130(papercolor.i2c())
if clock.is_valid():
    print(clock.datetime())
```

`set_datetime(...)` is explicit, supports 2000–2099, temporarily sets STOP,
clears only the voltage-loss flag after writing the complete time, and restores
the prior STOP policy. Control Register 1 is never written by this module, so
backup charging cannot be changed. Alarm programming disables AIE first and
enables it only after all date/time and flag writes succeed.

## Bring-up requirements

Read and preserve validity/voltage flags; distinguish invalid time from a
valid calendar. Test leap day and date rollover, alarm/timer flag clearing,
and the representation conversion to `machine.RTC`.

For wake testing, configure RX8130 IRQ and PMIC PYG2 together. Merely putting
the ESP32 to sleep is different from turning its supply off through M5PM1.
Do not enable the RTC's backup-battery charging function until the actual
board backup-supply circuit and required settings have been verified.

## Peripheral-aware ESP deep sleep

The ROMFS `papercolor_sleep` helper performs explicit cleanup, not PMIC power
removal:

```python
import asyncio
from papercolor_sleep import deepsleep

asyncio.run(deepsleep(2000))
```

For an active application, stop frontend refresh producers and close open
files first. Pass owned objects in cleanup order, for example
`await deepsleep(2000, display=canvas, peripherals=(speaker, storage, leds, grove))`.
Cleanup syncs filesystems, calls each supplied `close()`, awaits the display's
bounded physical completion (including Canvas pending work), then closes it.
It stops at the first failure and does not sleep. An SD unmount failure now
leaves the mounted card and transport powered for recovery/retry; it is not
permission to remove the card. Do not pass an un-stopped optional frontend
that can enqueue another refresh during the wait.

A positive millisecond timer is mandatory as a recovery fallback. Optional
`wake_pin=papercolor.BUTTON_B` or `wake_pin=papercolor.RTC_IRQ` enables one
active-low input using ESP EXT0; an already asserted input cancels sleep.
The helper owns EXT0/EXT1 configuration for this operation, clearing EXT1
and replacing EXT0. Native sleep errors propagate and disable EXT0 again.
Other active peripherals must be explicitly supplied; the helper does not
discover arbitrary application-owned resources or close shared board buses.
Existing driver lifecycle rules still determine which prior rail states are
restored, so this is not a promise that every supply becomes off.

For RTC wake, first validate the clock and arrange the next RX8130 minute/hour
alarm using `set_alarm`. `alarm_state()` provides an opaque five-byte snapshot
and refuses to discard an already pending alarm. M5PM1
`prepare_rtc_wake()` configures PYG2 as a pulled-up, falling-edge wake input
and returns its prior configuration; a conflicting PYG0 wake is rejected.
`restore_alarm(state)` and `restore_rtc_wake(state)` restore only the fields
they own, leaving charging, unrelated pins and timers untouched.

**Deep sleep restarts Python; it does not return through `finally`.**
Applications must retain recovery state before arming and restore RTC/PMIC
configuration early on the next boot, including interrupted preparations.
The helper does not reserve or overwrite `machine.RTC().memory()`.
The guarded [hardware fixture](../../tests/sleep_wake.py) demonstrates explicit
retained-state ownership, automatic application resume and bounded fallback
verification. It is an opt-in temporary `main.py`, never a default boot script.
See the [qualification evidence](../firmware/testing.md#peripheral-aware-sleep-and-wake-2026-12-16).

[CheckMIM search](https://checkmim.com/?q=rx8130) returned no indexed package
on the research date; the verified Codeberg repository demonstrates why
forge searches are still necessary.
