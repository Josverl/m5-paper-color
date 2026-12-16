// SPDX-License-Identifier: MIT

#pragma once

#include "py/obj.h"

#ifdef __cplusplus
extern "C" {
#endif

mp_obj_t ed2208_contract(void);
mp_obj_t ed2208_proof_start(void);
mp_obj_t ed2208_proof_busy(void);
mp_obj_t ed2208_is_open(void);
mp_obj_t ed2208_init(void);
mp_obj_t ed2208_upload(size_t n_args, const mp_obj_t* args);
mp_obj_t ed2208_blit_rgb565(size_t n_args, const mp_obj_t* args);
mp_obj_t ed2208_refresh_start(void);
mp_obj_t ed2208_busy(void);
mp_obj_t ed2208_sleep(void);
mp_obj_t ed2208_wake(void);
mp_obj_t ed2208_close(void);
mp_obj_t ed2208_sd_spi_obj(void);
mp_obj_t ed2208_spi_ready(void);
mp_obj_t ed2208_spi_sd_ready(void);

#ifdef __cplusplus
}
#endif
