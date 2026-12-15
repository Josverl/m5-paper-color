"""PaperColor C151 wiring constants; importing this module does not configure hardware."""

from micropython import const

BOARD = "M5STACK_PAPERCOLOR"

I2C_SCL = const(2)
I2C_SDA = const(3)
GROVE_SCL = const(5)
GROVE_SDA = const(4)

M5PM1_ADDR = const(0x6E)
SHT40_ADDR = const(0x44)
RTC_ADDR = const(0x32)
ES8311_ADDR = const(0x18)
ES7210_ADDR = const(0x40)

SPI_SCK = const(15)
SPI_MOSI = const(13)
SPI_MISO = const(14)
EPD_CS = const(44)
EPD_DC = const(43)
EPD_RST = const(12)
EPD_BUSY = const(11)
SD_CS = const(47)

BUTTON_A = const(10)
BUTTON_B = const(9)
BUTTON_C = const(1)
RGB = const(21)
IR_TX = const(48)
RTC_IRQ = const(7)

AUDIO_MCLK = const(42)
AUDIO_WS = const(41)
AUDIO_BCLK = const(40)
AUDIO_DIN = const(39)
AUDIO_DOUT = const(38)
AUDIO_POWER = const(45)
SPEAKER_ENABLE = const(46)

PMIC_EPD_ENABLE = const(0)
PMIC_SD_DETECT = const(1)
PMIC_RTC_IRQ = const(2)
PMIC_SD_ENABLE = const(3)
PMIC_SD_DETECT_ENABLE = const(4)
