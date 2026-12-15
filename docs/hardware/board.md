# Board identity and inventory

## Exact target

The target is [PaperColor, SKU C151](https://docs.m5stack.com/en/core/PaperColor),
also sold as [M5Paper Color ESP32S3 Dev Kit](https://shop.m5stack.com/products/m5paper-color-esp32s3-dev-kit).
It is **not** the original M5Paper, PaperS3, or PaperMono. Their display drivers,
touch controllers, power circuitry, and pin maps must not be assumed compatible.

The product title uses landscape **600 x 400**; the panel and native driver use
portrait **400 x 600**. This is orientation, not a different display.

## Vendor-confirmed specifications

| Area | Hardware / capability | Driver implications |
| --- | --- | --- |
| Processor | ESP32-S3R8, dual-core Xtensa LX7, up to 240 MHz | ESP32-S3 MicroPython target |
| Memory | 16 MB flash, 8 MB octal PSRAM | Match flash layout and PSRAM configuration |
| Radio | 2.4 GHz Wi-Fi | Use the firmware's network support |
| Display | 4-inch Spectra 6, ED2208-DOA / EL040EF1, 400 x 600 | SPI, six native pigment colors, long refresh |
| Power | M5PM1, USB-C 5 V input, 1250 mAh battery | Power-rail control is required for peripherals |
| Environment | SHT40 | Shared internal I2C, address `0x44` |
| RTC | RX8130CE | Shared I2C, `0x32`, alarm/wake routing |
| Audio output | ES8311, AW8737A, 1 W / 8 ohm speaker | I2C codec setup, I2S, GPIO enables |
| Audio input | MEMS microphone through ES7210, advertised AEC circuitry | ADC setup and channel/clock validation |
| Storage | microSD slot | SPI shared with display, switched power and detection |
| Controls | Three user buttons and a separate power button | GPIO buttons versus PMIC-managed power button |
| Indicators | Two addressable RGB LEDs | Data pin plus switched LED supply |
| Other I/O | IR emitter; HY2.0-4P Grove Port A | IR transmit only; external I2C/power control |
| Mechanical | 70.8 x 103.9 x 8.5 mm, 73.3 g | Enclosure and mounting references available |

Source: [official specifications and pin map](https://docs.m5stack.com/en/core/PaperColor).
No touch controller is listed for this board; do not infer touch support from
other M5Paper products.

## Component identification from the schematic

The [V0.5 schematic dated 2026-04-24](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1239/C151-SCH_PaperColor_V0.5_SCH_PDF_20260424_EN_2026_04_24_11_01_17.pdf)
also identifies:

- SHT40 variant: `SHT40I-AD1B-R2`.
- RGB LEDs: `WS2812B-4020`.
- Microphone: `LMA3729T381-0Y3S`.
- Power-controller MCU: `PY32L020F15U6`. Host software should use the documented
  **M5PM1 protocol**, not assume compatibility with an unrelated PMIC.

This establishes the documented design, not the revision fitted to a particular
unit. Check the actual board revision before relying on schematic-only details.

## Existing MicroPython board support

UiFlow2 includes a [PaperColor board configuration](../../upstream/m5stack/uiflow-micropython/m5stack/boards/M5STACK_PaperColor),
with [upstream configuration](https://github.com/m5stack/uiflow-micropython/tree/master/m5stack/boards/M5STACK_PaperColor).
Its configuration selects ESP32-S3, 16 MB QIO flash, octal PSRAM, and internal
I2C pins 2/3. It disables the UART REPL; generic ESP32 UART examples may conflict
with board wiring.

The [official UiFlow2 tutorial](https://docs.m5stack.com/en/uiflow2/papercolor/program)
documents vendor firmware availability. Its `M5` APIs are not evidence that the
same modules exist in generic upstream MicroPython.
