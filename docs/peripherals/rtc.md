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

## Bring-up requirements

Read and preserve validity/voltage flags; distinguish invalid time from a
valid calendar. Test leap day and date rollover, alarm/timer flag clearing,
and the representation conversion to `machine.RTC`.

For wake testing, configure RX8130 IRQ and PMIC PYG2 together. Merely putting
the ESP32 to sleep is different from turning its supply off through M5PM1.
Do not enable the RTC's backup-battery charging function until the actual
board backup-supply circuit and required settings have been verified.

[CheckMIM search](https://checkmim.com/?q=rx8130) returned no indexed package
on the research date; the verified Codeberg repository demonstrates why
forge searches are still necessary.
