# Schematics, datasheets, and mechanical references

Checked during research on **2026-12-15**. Follow original links for current
versions and redistribution terms; no vendor PDFs are copied into this repository.

## Board and system

| Document | Original location | Why it matters |
| --- | --- | --- |
| PaperColor hardware manual | [M5Stack](https://docs.m5stack.com/en/core/PaperColor) | Specifications, pin map, downloads |
| C151 schematic V0.5, 2026-04-24, three sheets | [Vendor PDF](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1239/C151-SCH_PaperColor_V0.5_SCH_PDF_20260424_EN_2026_04_24_11_01_17.pdf) | Net names, rail topology, exact components |
| Dimension drawing | [Vendor PDF](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1239/C151PaperColor_model_size.pdf) | Physical integration |
| Structure model | [M5_Hardware C151 directory](https://github.com/m5stack/M5_Hardware/tree/master/Products/C151_PaperColor/Structures) | PaperColor STL |
| ESP32-S3 datasheet | [Espressif](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf) | Electrical limits, memory variants, peripherals |
| ESP32-S3 technical reference manual | [Espressif](https://www.espressif.com/sites/default/files/documentation/esp32-s3_technical_reference_manual_en.pdf) | SPI, I2C, I2S, RMT and power details |
| ESP-IDF ESP32-S3 documentation | [Espressif](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/index.html) | Native implementation reference |

## Peripheral documents

| Part | Original / authoritative location | Coverage and qualification |
| --- | --- | --- |
| M5PM1 | [English protocol/datasheet PDF](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1207/M5PM1_Datasheet_EN.pdf) | Host register interface; primary power reference |
| M5PM1 on PaperColor | [Board power guide](https://docs.m5stack.com/en/arduino/papercolor/m5pm1) | Rail mapping, sleep, timers, RTC wake |
| SHT40 / SHT4x | [Sensirion product page](https://sensirion.com/products/catalog/SHT40) and [datasheet V7.3 PDF](https://sensirion.com/media/documents/33FD6951/6A7C10A0/HT_DS_Datasheet_SHT4x_V7.3.pdf) | Commands, conversion, CRC, heater limits |
| RX8130CE | [Epson product page](https://www.epsondevice.com/crystal/en/products/rtc/rx8130ce.html) | Authoritative download index |
| RX8130CE detailed registers | [Epson English application manual](https://download.epsondevice.com/td/pdf/app/RX8130CE_en.pdf) | Calendar, alarm, timer, flags, backup supply |
| RX8130CE brief | [Epson English brief](https://download.epsondevice.com/td/pdf/brief/RX8130CE_en.pdf) | Overview and electrical characteristics |
| RX8130CE vendor-linked alternative | [M5Stack Chinese PDF](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1132/RX8130CE_cn.pdf) | Alternative supplied by board vendor |
| ES8311 | [M5Stack-hosted English PDF](https://m5stack.oss-cn-shenzhen.aliyuncs.com/resource/docs/products/atom/Atomic%20Echo%20Base/ES8311.pdf) | Codec electrical and interface documentation |
| ES7210 | [Everest Semiconductor product brief](http://www.everest-semi.com/pdf/ES7210%20PB.pdf) | ADC overview; not a substitute for complete programming documentation |
| Spectra 6 technology | [E Ink](https://www.eink.com/brand/detail/Spectra6) | Technology overview, not the board's command set |

## Documentation gaps and cautions

- **ED2208-DOA / EL040EF1:** the board manual confirms the panel identity.
  A freely accessible, manufacturer-hosted full programming datasheet was not
  verified. Use the exact [M5GFX panel implementation](../../upstream/m5stack/M5GFX/src/lgfx/v1/panel/Panel_ED2208.inl)
  and its [initialization table](../../upstream/m5stack/M5GFX/src/lgfx/v1/panel/Panel_ED2208.hpp)
  as the best verified public driver reference. A
  [Panelook listing](https://cn.panelook.com/EL040EF1_E_Ink_4.0_EPD_overview_71546.html)
  corroborates the alias but is secondary and may require registration.
- **AW8737A:** indexed distributor/manufacturer PDFs encountered in search
  were marked confidential. They are not mirrored or used as a programming
  authority here. Use the public schematic, GPIO46 mapping, and
  [M5Unified board code](https://github.com/m5stack/M5Unified/blob/master/src/M5Unified.inl).
- **WS2812B-4020 and LMA3729T381-0Y3S:** identities are schematic-confirmed;
  a separately verified exact-variant manufacturer datasheet is not included.
  The RGB protocol has a usable MicroPython implementation; the microphone is
  accessed through ES7210, not through its own digital driver.
- A family datasheet's best accuracy, capabilities, or supported addresses
  must not be attributed to every fitted variant. Use the C151 pin map and BOM
  identities when selecting settings.
