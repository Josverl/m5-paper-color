// SPDX-License-Identifier: MIT

#ifndef PAPERCOLOR_LVGL_MP_INT_COMPAT_H
#define PAPERCOLOR_LVGL_MP_INT_COMPAT_H

#include "py/objint.h"

// The pinned generator ignores the old API's overflow result: retain truncation.
static inline void mp_obj_int_to_bytes_impl(mp_obj_t obj, bool big_endian, size_t len, byte *buf) {
    mp_obj_int_to_bytes(obj, len, buf, big_endian, false, false);
}

#endif
