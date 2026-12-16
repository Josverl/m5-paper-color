# M5PM1 and power sequencing

## Sources

- [M5PM1 datasheet / protocol](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1207/M5PM1_Datasheet_EN.pdf).
- [PaperColor rail and wake guide](https://docs.m5stack.com/en/arduino/papercolor/m5pm1).
- [Official M5PM1 C++ library](https://github.com/m5stack/M5PM1),
  [local source](../../upstream/m5stack/M5PM1/src/M5PM1.cpp).
- [Official pure-Python M5PM1 driver](https://github.com/m5stack/uiflow-micropython/blob/master/m5stack/libs/driver/m5pm1.py),
  [local source](../../upstream/m5stack/uiflow-micropython/m5stack/libs/driver/m5pm1.py).
- [Community ESPHome reference](https://github.com/PFalko/m5stack-papercolor-esphome),
  [local repository](../../upstream/community/m5stack-papercolor-esphome).

## Board role

M5PM1 is at I2C `0x6E`, on GPIO2/3. It controls rail enables, five
power-controller GPIOs, battery/input measurements, timers, wake events, and
power-button behavior. A functioning ESP32 does not imply the display, SD,
RGB, or Grove supply is enabled.

The rails are independently sourced from the system supply; the vendor's
L0/L1/L2/L3A/L3B terminology does **not** describe a simple series chain.
See the [PMIC pin table](../hardware/pinout.md).

## Reuse assessment

The pinned UiFlow2 source contains a substantial `M5PM1` Python class with
register constants, GPIO wrappers, power controls, measurements, timers, wake,
and event handling. This is a better initial reuse candidate than immediately
porting the whole Arduino library.

The ROMFS `m5pm1` module is a minimal MIT adaptation for this board. It exposes
read-only identity, source and enable status plus explicit setters for RGB LDO,
Grove boost, display PYG0, SD PYG3 and SD-detect PYG4. Setters return the
previous state and use read-modify-write operations, so unrelated register
bits are preserved. It deliberately excludes charging, battery limits,
power-button policy, shutdown and download commands.

Enabling the display also selects push-pull drive for PYG0 (register `0x13`,
bit 0). A high output latch in open-drain mode did not power the display
correctly during the native hardware proof. Reading the latch alone is not
proof of a working rail.

```python
import papercolor

pmic = papercolor.power()
original = pmic.set_rgb_power(not pmic.is_rgb_power_enabled())
assert pmic.is_rgb_power_enabled() != original
pmic.set_rgb_power(original)
```

`papercolor.power()` lazily creates one shared controller from the board's I2C
bus. The LDO example restores the original RGB supply state. Never toggle
Grove, display or SD supplies without confirming that attached devices are in a
safe idle state; the module does not infer rail usage.

Important behavior documented by the vendor: after M5PM1's I2C idle sleep,
the **first transaction wakes the controller and can fail**. The driver makes
one explicit wake attempt and ignores an `OSError` from that attempt only.
Normal register reads and writes are attempted once and report their address
and register on failure; arbitrary I2C errors are never hidden by retries.

## Bring-up requirements

1. Read device identity/revision at 100 kHz before writing power configuration.
2. Enable only the peripheral rail being tested; preserve unrelated register bits.
3. Verify display PYG0 and SD PYG3/4 independently.
4. Distinguish ESP32 deep sleep from M5PM1 shutdown: shutdown can remove MCU power
   and restart the program from reset on the next power-on event.
5. Confirm RTC interrupt configuration and PYG2 wake routing before shutdown.
6. Wait for display BUSY to clear and flush/unmount storage before cutting power.

Community reports about battery retention, USB transitions, and refresh timing
are useful test inputs, not verified guarantees for this board revision.
Do not change charge thresholds or battery settings merely by copying another
board's example.
