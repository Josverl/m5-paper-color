// SPDX-License-Identifier: MIT

#include "ed2208module.h"

static MP_DEFINE_CONST_FUN_OBJ_0(ed2208_contract_obj, ed2208_contract);

static const mp_rom_map_elem_t ed2208_module_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_ed2208_native) },
    { MP_ROM_QSTR(MP_QSTR_contract), MP_ROM_PTR(&ed2208_contract_obj) },
};
static MP_DEFINE_CONST_DICT(ed2208_module_globals, ed2208_module_globals_table);

const mp_obj_module_t ed2208_user_cmodule = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&ed2208_module_globals,
};

MP_REGISTER_MODULE(MP_QSTR_ed2208_native, ed2208_user_cmodule);
