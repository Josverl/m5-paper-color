// SPDX-License-Identifier: MIT

#pragma once

#include <driver/spi_master.h>

#ifdef __cplusplus
extern "C" {
#endif

esp_err_t ed2208_shared_spi_prepare(void);
spi_device_handle_t ed2208_shared_spi_display_device(void);
int ed2208_shared_spi_ready(void);
int ed2208_shared_spi_sd_ready(void);

#ifdef __cplusplus
}
#endif
