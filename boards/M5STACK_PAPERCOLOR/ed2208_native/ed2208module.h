// SPDX-License-Identifier: MIT

#pragma once

#include "py/obj.h"

#ifdef __cplusplus
extern "C" {
#endif

mp_obj_t ed2208_contract(void);
mp_obj_t ed2208_proof_start(void);
mp_obj_t ed2208_proof_busy(void);
mp_obj_t ed2208_sd_spi_obj(void);
mp_obj_t ed2208_spi_ready(void);
mp_obj_t ed2208_spi_sd_ready(void);

#ifdef __cplusplus
}
#endif
