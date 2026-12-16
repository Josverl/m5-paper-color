# SPDX-License-Identifier: MIT

set(LV_CONF_PATH "${CMAKE_CURRENT_LIST_DIR}/lv_conf.h")
set(LV_CONF_DIR "${CMAKE_CURRENT_LIST_DIR}")
set(LV_CFLAGS "-DLV_CONF_PATH=\"${LV_CONF_PATH}\"")

include("${MICROPY_DIR}/../../lib/lv_binding_micropython/micropython.cmake")

# Upstream truncates this generated file on reconfigure without invalidating it.
file(REMOVE "${LV_MP}")

# IDF compiles this source in both the main component and the final ELF target.
set_source_files_properties("${LV_MP}"
    DIRECTORY "${CMAKE_SOURCE_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}"
    PROPERTIES
    GENERATED TRUE
    COMPILE_OPTIONS "-include;${CMAKE_CURRENT_LIST_DIR}/mp_int_compat.h"
)
