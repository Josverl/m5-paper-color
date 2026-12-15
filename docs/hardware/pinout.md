# Pin map and shared resources

Primary source: [M5Stack PaperColor pin map](https://docs.m5stack.com/en/core/PaperColor).
Cross-check: [schematic](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1239/C151-SCH_PaperColor_V0.5_SCH_PDF_20260424_EN_2026_04_24_11_01_17.pdf)
and [M5GFX board wiring](../../upstream/m5stack/M5GFX/src/board_detect/m5/generated/esp32s3_board_data.hpp)
([upstream](https://github.com/m5stack/M5GFX/blob/master/src/board_detect/m5/generated/esp32s3_board_data.hpp)).

## Internal I2C

**SCL = GPIO2, SDA = GPIO3.** Start bring-up at **100 kHz**, matching the
M5PM1 vendor examples. Bus number is a software choice, not a different wiring:
UiFlow2's board defaults use I2C0; M5Unified's internal bus configuration uses I2C1.

| Device | 7-bit address | Additional routing |
| --- | --- | --- |
| M5PM1 | `0x6E` | Power, GPIO expansion, wake, button events |
| RX8130CE | `0x32` | RTC IRQ to ESP GPIO7 and PMIC PYG2 |
| SHT40 | `0x44` | Powered from 3V3_L2 |
| ES8311 | `0x18` | Audio rail enabled by ESP GPIO45 |
| ES7210 | `0x40` | Same audio rail |

The audio devices may be absent from an I2C scan while their rail is off.
M5PM1's first transaction after its I2C idle sleep may fail as part of waking it;
see [power notes](../peripherals/power.md).

## Display and microSD: shared SPI

| Signal | ESP32-S3 GPIO | Consumer |
| --- | --- | --- |
| SCK | 15 | Display and SD |
| MOSI | 13 | Display and SD |
| MISO | 14 | SD; display is write-only in the vendor driver |
| Display CS | 44 | Display only |
| Display DC | 43 | Display command/data |
| Display RST | 12 | Display reset |
| Display BUSY | 11 | **Low = busy** in the pinned M5GFX implementation |
| SD CS | 47 | SD only |

Use separate chip selects and serialize transfers. Do not initialize SD and
display as independent owners of the same pins without bus coordination.
The pinned M5GFX board configuration selects SPI2, 4 MHz display writes, and
400 x 600 native geometry; SD may need different SPI settings.

## Audio

| Signal | GPIO |
| --- | --- |
| I2S MCLK | 42 |
| I2S LRCK / WS | 41 |
| I2S BCLK / SCK | 40 |
| ES7210 data to ESP | 39 |
| ESP data to ES8311 | 38 |
| Audio codec/microphone power enable | 45 |
| AW8737A speaker amplifier enable | 46 |

Both audio chips share clocks. Configure the codec and ADC to match the chosen
I2S mode; copying another ESP32 board's audio pin defaults is not sufficient.

## Other ESP32 GPIOs

| Function | GPIO / connector |
| --- | --- |
| Button A / USER_KEY3 | 10 |
| Button B / USER_KEY2 | 9 |
| Button C / USER_KEY1 | 1 |
| RTC IRQ | 7 |
| IR TX | 48 |
| RGB data | 21, two WS2812B-compatible LEDs |
| Grove Port A | Yellow GPIO4 (SDA), white GPIO5 (SCL), red 5 V, black GND |

Button polarity is active-low in the schematic/application references. The
separate power button is handled by M5PM1, not a fourth ordinary GPIO button.
Port A power is 5 V; this does not make ESP32 signal pins 5 V tolerant.

## M5PM1 outputs: not ESP GPIO numbers

| PMIC signal | Board function |
| --- | --- |
| PYG0 | E-paper power enable |
| PYG1 | SD card insertion detection |
| PYG2 | RTC interrupt / wake input |
| PYG3 | SD power enable |
| PYG4 | SD detection enable / pull-up control |
| DCDC3V3_EN_PP | Main 3V3_L2 enable |
| LDO3V3_EN_PP | RGB supply enable |
| BOOST5V_EN_PP | Grove power-direction / boost control |

Do not pass `PYG0` as `machine.Pin(0)`: it is a pin on the power controller.
The [vendor power guide](https://docs.m5stack.com/en/arduino/papercolor/m5pm1)
explains rail independence and retention.
