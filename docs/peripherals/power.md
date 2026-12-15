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

It imports MicroPython facilities and optionally uses `machine.PinBase`.
Verify which optional interfaces exist on the selected upstream MicroPython
release before extracting it. Its presence in vendor firmware does not by
itself establish compatibility with a generic filesystem deployment.

Important behavior documented by the vendor: after M5PM1's I2C idle sleep,
the **first transaction wakes the controller and can fail**. The Python source
includes a dedicated wake path. Preserve the documented wake handling rather
than hiding arbitrary I2C failures in blanket retries.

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
