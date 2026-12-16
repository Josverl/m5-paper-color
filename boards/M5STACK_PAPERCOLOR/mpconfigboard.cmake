# SPDX-License-Identifier: MIT

include(boards/mpconfigboard_esp32s3_common.cmake)

list(APPEND MICROPY_SOURCE_BOARD ${MICROPY_BOARD_DIR}/bootloader.c)

list(APPEND SDKCONFIG_DEFAULTS
    boards/sdkconfig.240mhz
    boards/sdkconfig.spiram_oct
    boards/sdkconfig.flash_qio_80m
    ${MICROPY_BOARD_DIR}/sdkconfig.board
)

set(MICROPY_FROZEN_MANIFEST ${MICROPY_BOARD_DIR}/manifest.py)
