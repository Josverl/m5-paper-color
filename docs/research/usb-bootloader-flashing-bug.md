# Draft: ESP32-S3 native USB bootloader transition requires host re-enumeration

Status: **draft, not submitted upstream**. Investigation: **2026-12-16**.
Tracking: Beads `m5paco-691` (P0).

**Follow-up:** a PaperColor firmware fix now passes repeated esptool-only
write/boot cycles; see [candidate verification](#candidate-verification).
The initial observations below describe the firmware before this fix.

## Summary and impact

Starting esptool from running MicroPython fails before any flash write on both
the M5Stack PaperColor and a generic ESP32-S3 board. The failure occurs during
DTR/RTS control requests, with `OSError: [Errno 71] Protocol error`.

A targeted Linux USB reset, without physically unplugging either board, made
both devices enumerate as the ROM USB-Serial/JTAG interface. Esptool could then
connect and return each board to MicroPython using its watchdog-reset option.

This removed the need to unplug for the initial recovery, but did not by itself
provide an esptool-only, unattended flashing procedure: that recovery used the
separate Linux `usbreset` utility and elevated permissions.

## Possibly related

- https://github.com/espressif/esp-idf/issues/15597
- https://github.com/espressif/esp-idf/issues/19665
- https://github.com/espressif/arduino-esp32/issues/6762
- https://github.com/mu-editor/mu/issues/2313

## Environment

| Item | Observed |
| --- | --- |
| Host | Linux `7.0.0-48-generic`, native USB through `xhci_hcd` / `cdc_acm` |
| Esptool | PATH installation `5.7.0`; project-pinned installation `5.4.0` |
| PaperColor | ESP32-S3 revision v0.2, embedded 8 MB PSRAM |
| Generic board | ESP32-S3 revision v0.1, embedded 8 MB flash |
| PaperColor runtime | MicroPython `1.30.0-preview`, `52a96d352d`, built 2026-12-16 |
| Generic runtime | Initially reported `1.30.0-preview`, `preview.349.gf06d4d0d35.dirty`; exact source changes not established |
| Running USB | `303a:4001`, TinyUSB CDC |
| ROM USB | `303a:1001`, product `USB JTAG/serial debug unit` |

At the start, PaperColor was `/dev/ttyACM0`, physical USB path `1-2`;
the generic board was `/dev/ttyACM1`, physical path `1-1`. These tty numbers
are observations, not stable device selectors. Runtime and ROM serial-number
strings also differ in format.

## Expected behavior

An explicitly selected board should transition from running MicroPython to
ROM download mode, accept an esptool write with verification, and return to
MicroPython without buttons, cable reconnection, or an additional USB utility.
Two connected boards must not cause selection of the wrong target.

## Reproduction and observations

Close other serial clients and start with the selected board running MicroPython.
The following non-writing probe isolates bootloader entry:

```sh
esptool --chip esp32s3 --port /dev/ttyACM0 \
    --connect-attempts 1 --after no-reset chip-id
```

Repeat with the generic board's explicitly identified port.

1. **Default reset, esptool 5.7.0:** both boards failed during reset, before
   chip identification or flash operations. The traceback ended in
   `esp_pylib.serial_reset.unix_tight_bootloader_reset`, at `TIOCMSET`,
   with `OSError: [Errno 71] Protocol error`.
2. **Alternative reset:** `--before usb-reset` did not solve entry.
   The generic board with esptool 5.4.0 failed with the same errno while
   reopening the serial port and updating RTS. PaperColor with 5.7.0,
   after recovery to MicroPython, failed synchronization with
   `Invalid head of packet (0x08)`.
   These are different test combinations, not a complete version/reset matrix.
3. **Host view after failed default reset:** both devices still appeared as
   runtime USB `303a:4001`; there was no corresponding disconnect/re-enumeration
   in the inspected kernel log. Subsequent serial/control probes were
   unresponsive or returned errno 71. A stale runtime descriptor does not
   establish that MicroPython is still executing.
4. **Targeted host USB reset:** resetting each selected USB device caused
   Linux to report `device firmware changed`, disconnect it, and enumerate
   `303a:1001`. Esptool then identified the expected chip/MAC on each physical
   USB path.
5. **Return to runtime:** esptool `--before no-reset --after watchdog-reset
   --no-stub chip-id` succeeded on both ROM interfaces. Both runtime USB
   identities reappeared. PaperColor also answered a serial REPL query with
   its expected board identity; the generic REPL was not separately verified.

No firmware writes or whole-chip erases were performed during the initial
investigation described above; the later candidate tests below did write firmware.
Earlier work recorded in `m5paco-691` and the [build guide](../firmware/build.md)
did successfully flash PaperColor after manual recovery, verify the written
hash, and import `papercolor` from ROMFS. That earlier result is not a
repeat-flashing test of the workaround below.

## Verified diagnostic workarounds

### Recover the ROM interface without unplugging

After the failed transition, identify the affected device's **current** USB
bus/device address, for example with `lsusb`. Reset only that device:

```sh
sudo -A usbreset BUS/DEVICE
```

In this test, `usbreset` printed `failed [No such device]` for each board.
Nevertheless, kernel logs and the new ROM USB descriptors confirmed
re-enumeration. Do not treat the utility's exit status or that message as
proof of either success or failure; verify the new interface and target
identity before writing. Bus/device addresses change across enumeration.

This is a Linux diagnostic recovery, **not an esptool-only solution**.
It was tested once per board following failed reset probes.

### Leave ROM download mode

Once the confirmed target is visible as `303a:1001`:

```sh
esptool --chip esp32s3 --port CONFIRMED_ROM_PORT \
    --before no-reset --after watchdog-reset --no-stub chip-id
```

This succeeded on both boards. Wait for runtime USB re-enumeration and identify
the target again before opening its REPL. The project's existing
`just leave-bootloader PORT` recipe uses these options.

Physical cable reconnection remains an earlier observed troubleshooting
workaround, but was not necessary for the two recoveries above.

## Interpretation, not yet a proven root cause

The evidence points to a USB handover/re-enumeration problem: after line-control
reset fails, a host bus reset reveals the ROM interface while preserving the
physical board identity. It does **not** prove which firmware/driver operation
omits or mishandles the disconnect.

The inspected MicroPython source enables the ESP32 DTR/RTS bootloader callback.
That callback schedules bootloader entry after 250 ms; the ESP32-S3 path
switches the internal PHY from OTG to Serial/JTAG, prepares USB persistence,
sets the force-download flag, and restarts. The inspected `usb_usj_mode()`
does not explicitly call `tud_disconnect()` before switching PHY ownership.
A missing disconnect interval is a candidate to test, not an established fix.

Related upstream reports must not be conflated:

- [espressif/esp-idf#15912](https://github.com/espressif/esp-idf/issues/15912):
  PHY-switching regression and reports of missing host re-enumeration.
  Its discussed fix is not yet demonstrated relevant to this build.
- [espressif/esp-idf#9826](https://github.com/espressif/esp-idf/issues/9826):
  USB-Serial/JTAG restoration after TinyUSB initialization/reset.
- [espressif/esp-idf#13287](https://github.com/espressif/esp-idf/issues/13287):
  remaining in download mode after a USB serial reset; a distinct exit problem.

No evidence currently establishes a need for UF2, a custom second-stage
bootloader, or M5Stack's vendor boot hook. Reproducing the failure on a generic
S3 also means it is not established as PaperColor-specific.

## Required follow-up / acceptance

1. Capture USB control/disconnect timing around the failing transition and
   establish whether the firmware switches PHY before the host sees detach.
2. Test an explicit firmware disconnect and sufficient detach interval before
   the PHY switch, without changing unrelated board behavior. Compare the
   existing firmware and candidate on the same host and board.
3. Determine whether esptool also needs to reopen the interface after
   re-enumeration, using stable physical identity rather than a cached tty.
4. On both boards, verify at least three consecutive cycles from running
   firmware through a real write, hash verification, and responsive MicroPython,
   with no cable/button intervention. Use board-appropriate images.
5. Verify PaperColor ROMFS/imports remain usable and leave both devices running.

These criteria cover both comparison boards. The PaperColor portion now passes
the candidate tests below; equivalent generic-board firmware qualification
remains outstanding.

## Candidate verification

Later on 2026-12-16, a controlled REPL experiment on **both** boards configured
`machine.USBDevice()` with `BUILTIN_DEFAULT`, activated it, deactivated it,
waited 200 ms, and called `machine.bootloader()`. Both immediately detached and
enumerated as ROM `303a:1001` without a host USB reset or cable operation.
This was a diagnostic experiment, not the delivered flashing procedure.

The PaperColor fix adds a board-specific `MICROPY_BOARD_ENTER_BOOTLOADER` hook:
`tud_disconnect()`, a 200 ms delay, then the existing
`machine_bootloader_rtc()`. This preserves TinyUSB CDC and the normal RTC/PHY
bootloader implementation. It does not replace the second-stage bootloader.
The successful controlled comparison identifies the missing detectable detach
as the practical cause of the tested handover failure; the exact lower-level
USB electrical/control timing has not been captured.

Verification:

- Fresh USB-free build using the project's pinned ESP-IDF **5.5.6** container.
  The linker map includes `papercolor_enter_bootloader`.
- Candidate merged image: **1,878,208 bytes**,
  SHA-256 `0db1ddc21c2d04934a74896229d88c521138cbdcf7592b1f578337f54f5a78fc`.
- Candidate and existing PaperColor partition-table binaries compare equal.
- Initial candidate installation used the diagnostic explicit-detach experiment,
  then esptool writing with hash verification and watchdog reset.
- One subsequent complete esptool **5.7.0** repeat write passed from the candidate.
- Three consecutive full esptool **5.4.0** repeat writes passed, each with
  `Hash of data verified`. Before each write the runtime REPL confirmed the
  expected device ID, PaperColor board identity, and `papercolor` loaded from
  `/rom/lib/papercolor.py`.
- Repeat writes used the stable physical `/dev/serial/by-path` port, default
  esptool reset timing, and `--after watchdog-reset`. No mpflash, REPL bootloader
  command, host USB reset, button, or cable operation was used during these
  repeat-write cycles.
- The updated `just flash` recipe then passed another full **5.7.0** write
  using the qualified isolated build. Final serial checks confirmed responsive
  MicroPython on both boards, the corrected PaperColor's ROMFS import, and the
  generic board's original firmware version.
- The generic board's original firmware was not replaced. Its explicit-detach
  experiment and watchdog return passed, but three write/boot cycles of a
  corrected generic image have **not** been tested.

The candidate was built against the worktree's in-progress native display
sources. Only the USB bootloader hook and related flashing documentation/recipe
belong to this fix; display/peripheral functionality was not qualified here.

The standard `make firmware JOBS=4` command first failed because the existing
`uv.lock` did not match the manifest. Running the existing build script with
the installed interpreter then hit duplicate generated QSTR enumerators in
the pre-existing build directory. Neither unrelated issue was changed;
a fresh `build/M5STACK_PAPERCOLOR-usb-reset` output directory built successfully.

For the supported repeat-flash command and one-time migration caveat, see the
[build guide](../firmware/build.md#repeat-flashing-without-unplugging).

## References

- [Esptool reset options](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/advanced-options.html)
- [Esptool USB troubleshooting](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/troubleshooting.html)
- [MicroPython CDC callback](../../lib/micropython/shared/tinyusb/mp_usbd_cdc.c)
- [MicroPython ESP32 PHY handover](../../lib/micropython/ports/esp32/usb.c)
- [MicroPython ESP32 bootloader entry](../../lib/micropython/ports/esp32/modmachine.c)
