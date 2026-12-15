// SPDX-FileCopyrightText: Copyright (c) 2026 M5Stack
// SPDX-License-Identifier: MIT AND FreeBSD-3-Clause

#include <driver/spi_master.h>

#include "board_detect/m5/generated/esp32s3_board_data.hpp"
#include "lgfx/v1/panel/Panel_ED2208.hpp"

extern "C" {
#include "ed2208module.h"
}

namespace
{
namespace specs = m5gfx::board_detect::m5::specs::papercolor;
namespace wiring = m5gfx::board_detect::m5::wiring::papercolor;
static_assert(sizeof(lgfx::Panel_ED2208) > 0);
static_assert(specs::panel_ed2208::width == 400);
static_assert(specs::panel_ed2208::height == 600);
}

mp_obj_t ed2208_contract(void)
{
    mp_obj_t values[] = {
        MP_OBJ_NEW_SMALL_INT(specs::panel_ed2208::width),
        MP_OBJ_NEW_SMALL_INT(specs::panel_ed2208::height),
        MP_OBJ_NEW_SMALL_INT(specs::panel_ed2208::width * specs::panel_ed2208::height / 2),
        MP_OBJ_NEW_SMALL_INT(specs::bus_host),
        MP_OBJ_NEW_SMALL_INT(specs::bus_freq_write),
        MP_OBJ_NEW_SMALL_INT(wiring::display_sclk),
        MP_OBJ_NEW_SMALL_INT(wiring::display_mosi),
        MP_OBJ_NEW_SMALL_INT(wiring::display_miso),
        MP_OBJ_NEW_SMALL_INT(wiring::display_cs),
        MP_OBJ_NEW_SMALL_INT(wiring::display_dc),
        MP_OBJ_NEW_SMALL_INT(wiring::display_rst),
        MP_OBJ_NEW_SMALL_INT(wiring::display_busy),
        mp_const_false,
    };
    return mp_obj_new_tuple(sizeof(values) / sizeof(values[0]), values);
}
