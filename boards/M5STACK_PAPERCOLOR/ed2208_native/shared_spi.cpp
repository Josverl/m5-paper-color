// SPDX-License-Identifier: MIT

#include "shared_spi.h"

#include <driver/gpio.h>
#include <string.h>

extern "C" {
#include "py/obj.h"
#include "py/objarray.h"
#include "py/runtime.h"
}

namespace
{
constexpr spi_host_device_t host = SPI2_HOST;
constexpr int pin_sclk = 15;
constexpr int pin_mosi = 13;
constexpr int pin_miso = 14;
constexpr int display_cs = 44;
constexpr int sd_cs = 47;

spi_device_handle_t display_device = nullptr;
spi_device_handle_t sd_device = nullptr;
bool host_ready = false;

esp_err_t add_display_device()
{
    spi_device_interface_config_t config = {};
    config.clock_speed_hz = 4'000'000;
    config.mode = 0;
    // The M5GFX adapter holds CS across command/data and row transfers.
    config.spics_io_num = -1;
    config.queue_size = 2;
    config.flags = SPI_DEVICE_HALFDUPLEX;
    return spi_bus_add_device(host, &config, &display_device);
}

esp_err_t add_sd_device(uint32_t baudrate)
{
    spi_device_interface_config_t config = {};
    config.clock_speed_hz = baudrate;
    config.mode = 0;
    config.spics_io_num = -1;
    config.queue_size = 2;
    return spi_bus_add_device(host, &config, &sd_device);
}

esp_err_t ensure_host()
{
    if (host_ready)
    {
        return ESP_OK;
    }

    gpio_set_direction((gpio_num_t)display_cs, GPIO_MODE_OUTPUT);
    gpio_set_direction((gpio_num_t)sd_cs, GPIO_MODE_OUTPUT);
    gpio_set_level((gpio_num_t)display_cs, 1);
    gpio_set_level((gpio_num_t)sd_cs, 1);

    spi_bus_config_t config = {};
    config.mosi_io_num = pin_mosi;
    config.miso_io_num = pin_miso;
    config.sclk_io_num = pin_sclk;
    config.quadwp_io_num = -1;
    config.quadhd_io_num = -1;

    esp_err_t result = spi_bus_initialize(host, &config, SPI_DMA_CH_AUTO);
    if (result != ESP_OK)
    {
        return result;
    }
    host_ready = true;

    result = add_display_device();
    if (result != ESP_OK)
    {
        spi_bus_free(host);
        host_ready = false;
        return result;
    }
    return ESP_OK;
}

void check_spi(esp_err_t result)
{
    if (result == ESP_OK)
    {
        return;
    }
    mp_raise_OSError(result);
}

void get_buffer(mp_obj_t value, mp_buffer_info_t *info, mp_uint_t flags)
{
    mp_get_buffer_raise(value, info, flags);
}
}

esp_err_t ed2208_shared_spi_prepare(void)
{
    return ensure_host();
}

spi_device_handle_t ed2208_shared_spi_display_device(void)
{
    return display_device;
}

int ed2208_shared_spi_ready(void)
{
    return host_ready;
}

int ed2208_shared_spi_sd_ready(void)
{
    return sd_device != nullptr;
}

extern "C" {

typedef struct
{
    mp_obj_base_t base;
} ed2208_sd_spi_obj_t;

static mp_obj_t ed2208_sd_spi_init(size_t n_args, const mp_obj_t *pos_args, mp_map_t *kw_args)
{
    enum
    {
        ARG_baudrate,
        ARG_polarity,
        ARG_phase,
    };
    static const mp_arg_t allowed[] = {
        {MP_QSTR_baudrate, MP_ARG_INT, {.u_int = 100000}},
        {MP_QSTR_polarity, MP_ARG_KW_ONLY | MP_ARG_INT, {.u_int = 0}},
        {MP_QSTR_phase, MP_ARG_KW_ONLY | MP_ARG_INT, {.u_int = 0}},
    };
    mp_arg_val_t args[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all(n_args - 1, pos_args + 1, kw_args, MP_ARRAY_SIZE(allowed), allowed, args);
    if (args[ARG_polarity].u_int != 0 || args[ARG_phase].u_int != 0)
    {
        mp_raise_ValueError(MP_ERROR_TEXT("SD SPI mode must be 0"));
    }

    check_spi(ensure_host());
    if (sd_device != nullptr)
    {
        check_spi(spi_bus_remove_device(sd_device));
        sd_device = nullptr;
    }
    check_spi(add_sd_device(args[ARG_baudrate].u_int));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(ed2208_sd_spi_init_obj, 1, ed2208_sd_spi_init);

static mp_obj_t ed2208_sd_spi_deinit(mp_obj_t self_in)
{
    (void)self_in;
    if (sd_device != nullptr)
    {
        check_spi(spi_bus_remove_device(sd_device));
        sd_device = nullptr;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(ed2208_sd_spi_deinit_obj, ed2208_sd_spi_deinit);

static mp_obj_t ed2208_sd_spi_write(mp_obj_t self_in, mp_obj_t buffer_in)
{
    (void)self_in;
    if (sd_device == nullptr)
    {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("SD SPI is not initialized"));
    }
    mp_buffer_info_t buffer;
    get_buffer(buffer_in, &buffer, MP_BUFFER_READ);
    spi_transaction_t transaction = {};
    transaction.length = buffer.len * 8;
    transaction.tx_buffer = buffer.buf;
    check_spi(spi_device_polling_transmit(sd_device, &transaction));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(ed2208_sd_spi_write_obj, ed2208_sd_spi_write);

static mp_obj_t ed2208_sd_spi_read(size_t n_args, const mp_obj_t *args)
{
    size_t length = mp_obj_get_int(args[1]);
    if (length > 32)
    {
        mp_raise_ValueError(MP_ERROR_TEXT("SD SPI read request too large"));
    }
    uint8_t fill = n_args > 2 ? mp_obj_get_int(args[2]) : 0x00;
    if (sd_device == nullptr)
    {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("SD SPI is not initialized"));
    }
    uint8_t tx[32];
    uint8_t rx[32];
    memset(tx, fill, length);
    spi_transaction_t transaction = {};
    transaction.length = length * 8;
    transaction.tx_buffer = tx;
    transaction.rx_buffer = rx;
    check_spi(spi_device_polling_transmit(sd_device, &transaction));
    return mp_obj_new_bytes(rx, length);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(ed2208_sd_spi_read_obj, 2, 3,
    ed2208_sd_spi_read);

static mp_obj_t ed2208_sd_spi_readinto(size_t n_args, const mp_obj_t *args)
{
    mp_buffer_info_t buffer;
    get_buffer(args[1], &buffer, MP_BUFFER_WRITE);
    uint8_t fill = n_args > 2 ? mp_obj_get_int(args[2]) : 0x00;
    if (sd_device == nullptr)
    {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("SD SPI is not initialized"));
    }

    uint8_t tx[32];
    memset(tx, fill, sizeof(tx));
    uint8_t *destination = (uint8_t *)buffer.buf;
    size_t remaining = buffer.len;
    while (remaining)
    {
        size_t count = remaining < sizeof(tx) ? remaining : sizeof(tx);
        spi_transaction_t transaction = {};
        transaction.length = count * 8;
        transaction.tx_buffer = tx;
        transaction.rx_buffer = destination;
        check_spi(spi_device_polling_transmit(sd_device, &transaction));
        destination += count;
        remaining -= count;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(ed2208_sd_spi_readinto_obj, 2, 3,
    ed2208_sd_spi_readinto);

static mp_obj_t ed2208_sd_spi_write_readinto(mp_obj_t self_in, mp_obj_t source_in,
                                             mp_obj_t destination_in)
{
    (void)self_in;
    if (sd_device == nullptr)
    {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("SD SPI is not initialized"));
    }
    mp_buffer_info_t source;
    mp_buffer_info_t destination;
    get_buffer(source_in, &source, MP_BUFFER_READ);
    get_buffer(destination_in, &destination, MP_BUFFER_WRITE);
    if (source.len != destination.len)
    {
        mp_raise_ValueError(MP_ERROR_TEXT("SPI buffers must have equal length"));
    }
    spi_transaction_t transaction = {};
    transaction.length = source.len * 8;
    transaction.tx_buffer = source.buf;
    transaction.rx_buffer = destination.buf;
    check_spi(spi_device_polling_transmit(sd_device, &transaction));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_3(ed2208_sd_spi_write_readinto_obj,
    ed2208_sd_spi_write_readinto);

static const mp_rom_map_elem_t ed2208_sd_spi_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&ed2208_sd_spi_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_deinit), MP_ROM_PTR(&ed2208_sd_spi_deinit_obj)},
    {MP_ROM_QSTR(MP_QSTR_write), MP_ROM_PTR(&ed2208_sd_spi_write_obj)},
    {MP_ROM_QSTR(MP_QSTR_read), MP_ROM_PTR(&ed2208_sd_spi_read_obj)},
    {MP_ROM_QSTR(MP_QSTR_readinto), MP_ROM_PTR(&ed2208_sd_spi_readinto_obj)},
    {MP_ROM_QSTR(MP_QSTR_write_readinto), MP_ROM_PTR(&ed2208_sd_spi_write_readinto_obj)},
};
static MP_DEFINE_CONST_DICT(ed2208_sd_spi_locals, ed2208_sd_spi_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    ed2208_sd_spi_type,
    MP_QSTR_SharedSD,
    MP_TYPE_FLAG_NONE,
    locals_dict, &ed2208_sd_spi_locals
);

static ed2208_sd_spi_obj_t ed2208_sd_spi = {{&ed2208_sd_spi_type}};

mp_obj_t ed2208_sd_spi_obj(void)
{
    return MP_OBJ_FROM_PTR(&ed2208_sd_spi);
}
}
