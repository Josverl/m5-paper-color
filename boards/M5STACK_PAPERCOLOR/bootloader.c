// SPDX-License-Identifier: MIT

#include "py/mphal.h"
#include "modmachine.h"
#include "tusb.h"

void papercolor_enter_bootloader(void) {
    // Let the host observe detach before the PHY switches to Serial/JTAG.
    tud_disconnect();
    mp_hal_delay_ms(200);
    machine_bootloader_rtc();
}
