# microSD, RGB, IR, buttons, and expansion

Hardware references: [official pin map](https://docs.m5stack.com/en/core/PaperColor)
and [board power guide](https://docs.m5stack.com/en/arduino/papercolor/m5pm1).

## microSD

- SCK GPIO15, MOSI GPIO13, MISO GPIO14, CS GPIO47.
- Shared physical SPI bus with the e-paper display, whose CS is GPIO44.
- M5PM1 PYG3 enables SD power, PYG4 enables card-detection circuitry, and PYG1
  reads insertion detection.

[CheckMIM's sdcard package](https://checkmim.com/packages/sdcard) points to
the [official MicroPython library driver](https://github.com/micropython/micropython-lib/tree/master/micropython/drivers/storage/sdcard);
the [local source](../../upstream/micropython/micropython-lib/micropython/drivers/storage/sdcard/sdcard.py)
is included. This is a pure-Python SPI block-device candidate. A firmware's
built-in `machine.SDCard` may also be usable, but its SPI host/pin ownership must
be checked before combining it with display access.

Test power-up delay, card absent/present, mount/read/write/unmount, and concurrent
application use of the display. Avoid powering off a mounted card. Use the
[MicroPython VFS documentation](https://docs.micropython.org/en/latest/library/vfs.html)
for the selected firmware version.

The ROMFS `papercolor_sd` wrapper uses the staged MIT `sdcard` driver with the
native `papercolor.spi()` transport. `card_present()` temporarily enables the
PMIC detect pullup and restores it. `open()` then powers the SD rail, creates
the card and leaves mounting explicit:

```python
import papercolor
from papercolor_sd import PaperColorSD

storage = PaperColorSD(papercolor.power(), papercolor.spi())
if storage.card_present():
    storage.open()
    storage.mount()
    try:
        pass  # use ordinary /sd file operations
    finally:
        storage.close()
```

`close()` unmounts first, drives CS inactive, removes only the shared SD device
and restores the original PYG3/PYG4/GPIO detect state. It never formats a card
or writes application files automatically.

If unmounting fails, `close()` raises without removing the SPI transport or
SD power; the mounted card remains accessible for recovery and a close retry.
Sleep preparation must abort rather than power off a still-mounted card.

The [shared-SPI hardware test](../../tests/shared_spi.py) qualified native
display/SD coexistence in both initialization orders, including verified file
roundtrips at 100 kHz, 400 kHz and 1.32 MHz during actual panel BUSY.
SD cleanup removes only its device; closing/reopening the display leaves a
mounted SD usable. Error cases retain the other client's state and safe rails.
See the [results and coverage limits](../firmware/testing.md#shared-displaysd-hardware-qualification-2026-12-16).
Run only with an approved card: the test creates/removes one dedicated new file
and refuses to overwrite an existing path. It never formats storage.

## Two RGB LEDs

GPIO21 carries the data stream. The schematic identifies WS2812B-4020 LEDs;
their supply is controlled by the M5PM1 LDO enable.

[CheckMIM neopixel](https://checkmim.com/packages/neopixel) links to the
[official driver](https://github.com/micropython/micropython-lib/tree/master/micropython/drivers/led/neopixel),
also available [locally](../../upstream/micropython/micropython-lib/micropython/drivers/led/neopixel/neopixel.py).
Check whether the chosen ESP32 firmware already includes `neopixel`.
Enable the supply first and start at low brightness. Verify GRB ordering and
both LED positions; the vendor power-guide example specifies GRB / 800 kHz.

M5PM1's generic NeoPixel features do not imply these board LEDs are wired to a
PMIC data output: the board's documented data signal is **ESP GPIO21**.

Use the ROMFS lifecycle wrapper rather than configuring the rail and driver
separately:

```python
import papercolor
from papercolor_rgb import RGBLEDs

leds = RGBLEDs(papercolor.power())
leds.open()
try:
    leds.set(((8, 0, 0), (0, 8, 0)))
finally:
    leds.close()
```

`open()` supplies the LDO only after an explicit call, `set()` accepts exactly
two RGB tuples, and the default component cap is 32. `close()` clears both
positions, restores the supply's original state and leaves the shared M5PM1
controller owned by the caller.

## Infrared transmitter

The board exposes an emitter on GPIO48; no onboard IR receiver is listed.

[peterhinch/micropython_ir](https://github.com/peterhinch/micropython_ir)
is included [locally](../../upstream/micropython/micropython_ir).
Its [transmitter guide](https://github.com/peterhinch/micropython_ir/blob/master/TRANSMITTER.md)
describes ESP32 RMT support and NEC/Sony/RC5/RC6 protocol classes. Use `ir_tx`,
not the receiver package, and replace example GPIO23 with board GPIO48.
Verify the installed firmware's RMT API and carrier behavior.

UiFlow2 also has a [native RMT IR module](../../upstream/m5stack/uiflow-micropython/m5stack/cmodules/rmt_ir);
this is firmware-specific rather than an independently loadable Python module.

## Buttons and power button

A = GPIO10, B = GPIO9, C = GPIO1, active-low. Standard `machine.Pin` plus
debounce/event handling should suffice. The ROMFS `papercolor_buttons` module
ports M5Unified's MIT-licensed 10 ms debounce and 500 ms hold behavior:

```python
from papercolor_buttons import PRESS, RELEASE
from papercolor_buttons import Buttons

buttons = Buttons()
while True:
    buttons.update()
    for button in (buttons.a, buttons.b, buttons.c):
        event = button.pop_event()
        if event in (PRESS, RELEASE):
            print(button.name, event)
```

GPIO IRQs feed a bounded event queue, so a short press is retained until the
application next calls `update()`. `update()` and `pop_event()` never wait.
Call `close()` to remove the handlers; injected pins remain owned by the
caller. Confirm short/long presses without blocking the application during the
display's long refresh. On the verified board, the physical **Up** control is
A, **Down** is B, and **Top** is C.

The separate power button belongs to the PMIC path. The vendor describes
single-click power-on/reset, double-click power-off, and a long hold for download
mode. Do not conflate this with ordinary user-button GPIO interrupts.

## Grove Port A

The HY2.0-4P connector is black GND, red 5 V, yellow GPIO4/SDA, white GPIO5/SCL.
It is separate from the onboard I2C bus on GPIO2/3.

The ROMFS `papercolor_grove.Grove` wrapper lazily creates `machine.I2C(1)` and
never powers the connector during construction. Opening without `power_on`
allows explicit low-level bus use. Enabling 5 V requires a nonempty fixture
identifier and an explicit method call:

The following powered example requires a **5 V-powered, 3.3 V-logic-compatible**
accessory. It is not suitable for a 3.3 V-only APDS-9960.

```python
import papercolor
from papercolor_grove import Grove

grove = Grove(papercolor.power())
grove.open(power_on=True, fixture="approved 5 V-powered accessory with 3.3 V I2C")
try:
    addresses = grove.i2c.scan()
finally:
    grove.close()
```

`close()` restores the original M5PM1 BOOST state and releases only a bus
created by the wrapper. The PMIC setting controls Grove 5 V output direction;
the ESP GPIO4/5 logic remains 3.3 V only. A 5 V power pin does not permit 5 V
logic on ESP32 GPIOs. Accessory-specific drivers are outside this scope.

For a 3.3 V-only fixture, use a verified independent regulated supply, common
ground, and the Grove signals only; isolate the red Grove VCC wire. Assert
BOOST off and call `open()` without power enable. A voltage present on the
disabled Grove output is not evidence of a regulated 3.3 V mode.

The [BMP180 hardware fixture](../../tests/grove.py) qualified the external
bus at 100 kHz using an owner-confirmed **5 V-input-rated breakout**, powered
from Grove with its independent supply disconnected. It checks chip identity,
actual compensated temperature/pressure conversions, internal SHT40/RTC
operation and exact PMIC restoration, then leaves BOOST off and the bus
released. It enables Grove power: do not run it with a bare BMP180,
a 3.3 V-only breakout or another power source attached. The BMP180 chip itself
is not 5 V tolerant. See the [results and coverage limits](../firmware/testing.md#grove-bmp180-conversion-run-1--passed).

## USB, Wi-Fi and BLE

These use the ESP32-S3 firmware's USB/network support, not new Python chip
drivers. Follow the [vendor flashing tutorial](https://docs.m5stack.com/en/uiflow2/papercolor/program)
and [ESP32 MicroPython documentation](https://docs.micropython.org/en/latest/esp32/quickref.html).
The [PaperColor bootloader-transition fix](../research/usb-bootloader-flashing-bug.md)
has separate repeat-flashing evidence; radio qualification does not replace
that fix or require reflashing.

All radio use is opt-in. The credential-free
[Wi-Fi/USB fixture](../../tests/wifi_usb.py) exposes
`run(ssid, password, challenge)` with runtime inputs, never a saved network
configuration. On an approved idle board it connects with a 20-second
deadline, verifies DHCP/DNS and real ROMFS peripheral operations, returns a
USB challenge digest, then disconnects/disables its interface. It refuses to
replace an already active Wi-Fi owner. Do not put credentials in checked-in
examples, shell arguments or logs.

BLE uses native `bluetooth`, without an extra chip driver or mandatory aioble
dependency. With explicit approval for both boards, run the pinned upstream
examples/tests, replacing both ports with the selected identities:

```sh
cd lib/micropython/tests
python3 run-multitests.py --permutations 1 \
  --test-instance port:PAPERCOLOR_PORT \
  --test-instance port:APPROVED_PEER_PORT \
  --result-dir /path/to/unique-results \
  multi_bluetooth/ble_gap_connect.py \
  multi_bluetooth/ble_gatt_data_transfer.py
```

These are two-board examples, not ordinary single-board tests. They exchange
the exact peer address through the host runner, advertise/connect only the
test peers, transfer known GATT writes/notifications and disable BLE on exit.
Never substitute discovery of arbitrary nearby equipment. Serialize these
multi-tests after all single-board workers.
The [hardware report](../firmware/testing.md#usbwi-fible-qualification-2026-12-16)
records passing direct-address BLE exchanges and USB/Wi-Fi/peripheral checks;
it does not claim simultaneous Wi-Fi/GATT throughput.
