// SPDX-License-Identifier: MIT

#include "ed2208module.h"
#include "shared_spi.h"

static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_contract_obj, ed2208_contract);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_proof_start_obj, ed2208_proof_start);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_proof_busy_obj, ed2208_proof_busy);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_is_open_obj, ed2208_is_open);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_init_obj, ed2208_init);
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(ed2208_upload_obj, 1, 2, ed2208_upload);
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(ed2208_blit_rgb565_obj, 7, 7, ed2208_blit_rgb565);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_refresh_start_obj, ed2208_refresh_start);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_busy_obj, ed2208_busy);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_sleep_obj, ed2208_sleep);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_wake_obj, ed2208_wake);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_close_obj, ed2208_close);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_sd_spi_obj_obj, ed2208_sd_spi_obj);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_spi_ready_obj, ed2208_spi_ready);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_spi_sd_ready_obj, ed2208_spi_sd_ready);

static const mp_rom_map_elem_t ed2208_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_ed2208_native) },
    { MP_ROM_QSTR(MP_QSTR_contract), MP_ROM_PTR(&ed2208_contract_obj) },
    { MP_ROM_QSTR(MP_QSTR_proof_start), MP_ROM_PTR(&ed2208_proof_start_obj) },
    { MP_ROM_QSTR(MP_QSTR_proof_busy), MP_ROM_PTR(&ed2208_proof_busy_obj) },
    { MP_ROM_QSTR(MP_QSTR_is_open), MP_ROM_PTR(&ed2208_is_open_obj) },
    { MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&ed2208_init_obj) },
    { MP_ROM_QSTR(MP_QSTR_upload), MP_ROM_PTR(&ed2208_upload_obj) },
    { MP_ROM_QSTR(MP_QSTR_blit_rgb565), MP_ROM_PTR(&ed2208_blit_rgb565_obj) },
    { MP_ROM_QSTR(MP_QSTR_refresh_start), MP_ROM_PTR(&ed2208_refresh_start_obj) },
    { MP_ROM_QSTR(MP_QSTR_busy), MP_ROM_PTR(&ed2208_busy_obj) },
    { MP_ROM_QSTR(MP_QSTR_sleep), MP_ROM_PTR(&ed2208_sleep_obj) },
    { MP_ROM_QSTR(MP_QSTR_wake), MP_ROM_PTR(&ed2208_wake_obj) },
    { MP_ROM_QSTR(MP_QSTR_close), MP_ROM_PTR(&ed2208_close_obj) },
    { MP_ROM_QSTR(MP_QSTR_sd_spi), MP_ROM_PTR(&ed2208_sd_spi_obj_obj) },
    { MP_ROM_QSTR(MP_QSTR_spi_ready), MP_ROM_PTR(&ed2208_spi_ready_obj) },
    { MP_ROM_QSTR(MP_QSTR_sd_ready), MP_ROM_PTR(&ed2208_spi_sd_ready_obj) },
};
static MP_DEFINE_CONST_DICT(ed2208_module_globals, ed2208_module_globals_table);

const mp_obj_module_t ed2208_user_cmodule = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&ed2208_module_globals,
};

MP_REGISTER_MODULE(MP_QSTR_ed2208_native, ed2208_user_cmodule);

mp_obj_t ed2208_spi_ready(void)
{
    return mp_obj_new_bool(ed2208_shared_spi_ready());
}

mp_obj_t ed2208_spi_sd_ready(void)
{
    return mp_obj_new_bool(ed2208_shared_spi_sd_ready());
}
