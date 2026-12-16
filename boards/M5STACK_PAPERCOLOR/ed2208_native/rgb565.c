// SPDX-License-Identifier: MIT

#include <stdint.h>

#include "ed2208module.h"
#include "py/runtime.h"

static uint8_t panel_color(uint16_t pixel)
{
    static const uint8_t colors[][4] = {
        {0, 0, 0, 0}, {1, 255, 255, 255}, {2, 255, 255, 0},
        {3, 255, 0, 0}, {5, 0, 0, 255}, {6, 0, 255, 0},
    };
    int red = (pixel >> 11) * 255 / 31;
    int green = ((pixel >> 5) & 63) * 255 / 63;
    int blue = (pixel & 31) * 255 / 31;
    int distance = 196608;
    uint8_t best = 0;
    for (size_t i = 0; i < MP_ARRAY_SIZE(colors); ++i) {
        int r = red - colors[i][1];
        int g = green - colors[i][2];
        int b = blue - colors[i][3];
        int candidate = r * r + g * g + b * b;
        if (candidate < distance) {
            distance = candidate;
            best = colors[i][0];
        }
    }
    return best;
}

mp_obj_t ed2208_blit_rgb565(size_t n_args, const mp_obj_t *args)
{
    (void)n_args;
    mp_buffer_info_t destination, source;
    mp_get_buffer_raise(args[0], &destination, MP_BUFFER_WRITE);
    int width = mp_obj_get_int(args[1]);
    int x = mp_obj_get_int(args[2]);
    int y = mp_obj_get_int(args[3]);
    int tile_width = mp_obj_get_int(args[4]);
    int tile_height = mp_obj_get_int(args[5]);
    mp_get_buffer_raise(args[6], &source, MP_BUFFER_READ);
    if (destination.len != 120000 || (width != 400 && width != 600)
        || tile_width <= 0 || tile_width > 600 || tile_height <= 0 || tile_height > 600
        || source.len != (size_t)tile_width * tile_height * 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid packed destination or RGB565 tile"));
    }
    if ((uintptr_t)source.buf < (uintptr_t)destination.buf + destination.len
        && (uintptr_t)destination.buf < (uintptr_t)source.buf + source.len) {
        mp_raise_ValueError(MP_ERROR_TEXT("RGB565 source overlaps destination"));
    }
    int height = 240000 / width;
    uint8_t *output = destination.buf;
    const uint8_t *input = source.buf;
    for (int row = 0; row < tile_height; ++row) {
        int64_t dy = (int64_t)y + row;
        if (dy < 0 || dy >= height) {
            continue;
        }
        for (int col = 0; col < tile_width; ++col) {
            int64_t dx = (int64_t)x + col;
            if (dx < 0 || dx >= width) {
                continue;
            }
            size_t offset = ((size_t)row * tile_width + col) * 2;
            uint8_t color = panel_color(input[offset] | ((uint16_t)input[offset + 1] << 8));
            size_t index = (size_t)dy * width + dx;
            unsigned shift = (index & 1) ? 0 : 4;
            output[index / 2] = (output[index / 2] & ~(15 << shift)) | (color << shift);
        }
    }
    return mp_const_none;
}
