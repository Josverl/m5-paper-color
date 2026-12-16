// SPDX-License-Identifier: MIT

#include "ed2208module.h"
#include "shared_spi.h"

static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_contract_obj, ed2208_contract);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_proof_start_obj, ed2208_proof_start);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_proof_busy_obj, ed2208_proof_busy);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_sd_spi_obj_obj, ed2208_sd_spi_obj);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_spi_ready_obj, ed2208_spi_ready);
static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_spi_sd_ready_obj, ed2208_spi_sd_ready);

static const mp_rom_map_elem_t ed2208_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_ed2208_native) },
    { MP_ROM_QSTR(MP_QSTR_contract), MP_ROM_PTR(&ed2208_contract_obj) },
    { MP_ROM_QSTR(MP_QSTR_proof_start), MP_ROM_PTR(&ed2208_proof_start_obj) },
    { MP_ROM_QSTR(MP_QSTR_proof_busy), MP_ROM_PTR(&ed2208_proof_busy_obj) },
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
