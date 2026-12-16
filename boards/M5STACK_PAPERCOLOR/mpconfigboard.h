#pragma once
// SPDX-License-Identifier: MIT

#define MICROPY_HW_BOARD_NAME               "M5Stack PaperColor"
#define MICROPY_HW_MCU_NAME                 "ESP32-S3R8"

#define MICROPY_HW_ENABLE_UART_REPL         (0)
#define MICROPY_HW_ENABLE_USBDEV            (1)
#define MICROPY_HW_USB_CDC                  (1)
#define MICROPY_HW_USB_PRODUCT_FS_STRING    "PaperColor (MicroPython)"

#define MICROPY_ESP32_USE_BOOTLOADER_RTC    (1)
#define MICROPY_BOARD_ENTER_BOOTLOADER(nargs, args) papercolor_enter_bootloader()
void papercolor_enter_bootloader(void);

#define MICROPY_VFS_ROM                     (1)

#if defined(MICROPY_PAPERCOLOR_LVGL)
// The binding's root pointers and flags otherwise survive a VM soft reset.
void mp_lv_deinit_gc(void);
#define MICROPY_PORT_INIT_FUNC              mp_lv_deinit_gc()
#endif

#define MICROPY_HW_I2C0_SCL                 (2)
#define MICROPY_HW_I2C0_SDA                 (3)
#define MICROPY_HW_I2C1_SCL                 (5)
#define MICROPY_HW_I2C1_SDA                 (4)

#define MICROPY_HW_SPI1_SCK                 (15)
#define MICROPY_HW_SPI1_MOSI                (13)
#define MICROPY_HW_SPI1_MISO                (14)

// SPI(2)'s generic S3 defaults overlap octal PSRAM; require explicit pins.
#define MICROPY_HW_SPI2_SCK                 (-1)
#define MICROPY_HW_SPI2_MOSI                (-1)
#define MICROPY_HW_SPI2_MISO                (-1)
