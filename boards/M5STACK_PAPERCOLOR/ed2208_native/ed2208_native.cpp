// SPDX-FileCopyrightText: Copyright (c) 2026 M5Stack
// SPDX-License-Identifier: MIT AND FreeBSD-3-Clause

#include <driver/spi_master.h>
#include <driver/gpio.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>

#include "board_detect/m5/generated/esp32s3_board_data.hpp"
#include "lgfx/v1/Bus.hpp"
#include "lgfx/v1/panel/Panel_ED2208.hpp"
#include "shared_spi.h"

extern "C" {
#include "ed2208module.h"
#include "py/mperrno.h"
#include "py/runtime.h"
}

namespace
{
namespace specs = m5gfx::board_detect::m5::specs::papercolor;
namespace wiring = m5gfx::board_detect::m5::wiring::papercolor;
static_assert(sizeof(lgfx::Panel_ED2208) > 0);
static_assert(specs::panel_ed2208::width == 400);
static_assert(specs::panel_ed2208::height == 600);

bool proof_active = false;

// Only the operations used by Panel_ED2208 are supported by this spike adapter.
class ProofBus : public lgfx::Bus_NULL
{
public:
    esp_err_t error = ESP_OK;
    size_t pixel_bytes = 0;

    bool init() override
    {
        error = ed2208_shared_spi_prepare();
        if (error == ESP_OK)
        {
            error = gpio_set_direction((gpio_num_t)wiring::display_dc, GPIO_MODE_OUTPUT);
        }
        return error == ESP_OK;
    }

    void beginTransaction() override
    {
        if (error == ESP_OK)
        {
            error = spi_device_acquire_bus(ed2208_shared_spi_display_device(), portMAX_DELAY);
            locked = error == ESP_OK;
        }
    }

    void endTransaction() override
    {
        if (locked)
        {
            spi_device_release_bus(ed2208_shared_spi_display_device());
            locked = false;
        }
    }

    uint8_t* getDMABuffer(uint32_t length) override
    {
        if (length > sizeof(row))
        {
            error = ESP_ERR_NO_MEM;
            return nullptr;
        }
        return row;
    }

    bool writeCommand(uint32_t value, uint_fast8_t bits) override
    {
        // Vendor init waits ignore timeout results; do not send after a timeout.
        if (!gpio_get_level((gpio_num_t)wiring::display_busy))
        {
            error = ESP_ERR_TIMEOUT;
        }
        writeBytes(reinterpret_cast<const uint8_t*>(&value), bits / 8, false, false);
        return error == ESP_OK;
    }

    void writeData(uint32_t value, uint_fast8_t bits) override
    {
        writeBytes(reinterpret_cast<const uint8_t*>(&value), bits / 8, true, false);
    }

    void writeBytes(const uint8_t* data, uint32_t length, bool dc, bool pixels) override
    {
        if (error != ESP_OK)
        {
            return;
        }
        if (!locked)
        {
            error = ESP_ERR_INVALID_STATE;
            return;
        }
        if (pixels)
        {
            constexpr uint8_t packed[] = {0x00, 0x11, 0x22, 0x33, 0x55, 0x66};
            for (uint32_t index = 0; index < length; ++index)
            {
                size_t band = (pixel_bytes + index) / 20000;
                if (band >= sizeof(packed) || data[index] != packed[band])
                {
                    error = ESP_ERR_INVALID_RESPONSE;
                    return;
                }
            }
        }
        error = gpio_set_level((gpio_num_t)wiring::display_dc, dc);
        if (error != ESP_OK)
        {
            return;
        }
        spi_transaction_t transaction = {};
        transaction.length = length * 8;
        transaction.tx_buffer = data;
        error = spi_device_polling_transmit(ed2208_shared_spi_display_device(), &transaction);
        if (error == ESP_OK && pixels)
        {
            pixel_bytes += length;
        }
    }

private:
    bool locked = false;
    alignas(4) uint8_t row[200];
};
}

mp_obj_t ed2208_proof_start(void)
{
    if (proof_active && !gpio_get_level((gpio_num_t)wiring::display_busy))
    {
        mp_raise_OSError(MP_EBUSY);
    }

    esp_err_t error = ESP_OK;
    int64_t start = esp_timer_get_time();
    int64_t initialized = start;
    int64_t uploaded = start;
    size_t native_bytes = 0;
    size_t pixels = 0;
    {
        ProofBus bus;
        lgfx::Panel_ED2208 panel;
        auto config = panel.config();
        config.panel_width = config.memory_width = specs::panel_ed2208::width;
        config.panel_height = config.memory_height = specs::panel_ed2208::height;
        config.pin_cs = wiring::display_cs;
        config.pin_rst = wiring::display_rst;
        config.pin_busy = wiring::display_busy;
        panel.config(config);
        panel.setBus(&bus);
        size_t free_before = heap_caps_get_free_size(MALLOC_CAP_8BIT);
        bool ready = panel.init(false);
        initialized = esp_timer_get_time();
        native_bytes = free_before - heap_caps_get_free_size(MALLOC_CAP_8BIT);
        error = bus.error;
        if (!ready && error == ESP_OK)
        {
            error = ESP_ERR_NO_MEM;
        }
        if (error == ESP_OK)
        {
            // Exact vendor palette, without dithering; this does not change waveform timing.
            constexpr lgfx::bgr888_t colors[] = {
                {0, 0, 0}, {255, 255, 255}, {255, 243, 56},
                {191, 0, 0}, {100, 64, 255}, {67, 138, 28},
            };
            panel.setEpdMode(lgfx::epd_mode_t::epd_fastest);
            for (int band = 0; band < 6; ++band)
            {
                panel.writeFillRectPreclipped(0, band * 100, 400, 100, colors[band].get());
            }
            proof_active = true;
            panel.display(0, 0, 400, 600);
            uploaded = esp_timer_get_time();
            error = bus.error;
            pixels = bus.pixel_bytes;
            if (error == ESP_OK && (pixels != 120000 || !panel.displayBusy()))
            {
                error = ESP_ERR_INVALID_RESPONSE;
            }
        }
    }
    // All native allocations and any acquired SPI lock are released before raising.
    if (error != ESP_OK)
    {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("ED2208 proof failed: %d; keep rail on"), error);
    }
    mp_obj_t values[] = {
        mp_obj_new_int((initialized - start) / 1000),
        mp_obj_new_int((uploaded - initialized) / 1000),
        mp_obj_new_int_from_uint(native_bytes),
        mp_obj_new_int_from_uint(pixels),
    };
    return mp_obj_new_tuple(MP_ARRAY_SIZE(values), values);
}

mp_obj_t ed2208_proof_busy(void)
{
    return mp_obj_new_bool(proof_active && !gpio_get_level((gpio_num_t)wiring::display_busy));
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
