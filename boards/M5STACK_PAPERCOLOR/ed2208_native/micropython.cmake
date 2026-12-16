# SPDX-License-Identifier: MIT

add_library(usermod_ed2208_native INTERFACE)

set(M5GFX_ROOT "${CMAKE_CURRENT_LIST_DIR}/../../../upstream/m5stack/M5GFX")

target_sources(usermod_ed2208_native INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/ed2208_native.cpp
    ${CMAKE_CURRENT_LIST_DIR}/ed2208module.c
    ${CMAKE_CURRENT_LIST_DIR}/rgb565.c
    ${CMAKE_CURRENT_LIST_DIR}/shared_spi.cpp
    ${CMAKE_CURRENT_LIST_DIR}/lgfx_panel.cpp
    ${CMAKE_CURRENT_LIST_DIR}/lgfx_spi.cpp
)

target_include_directories(usermod_ed2208_native INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
    ${M5GFX_ROOT}/src
    $ENV{IDF_PATH}/components/efuse/include
    $ENV{IDF_PATH}/components/efuse/esp32s3/include
)

target_link_libraries(usermod INTERFACE usermod_ed2208_native)
