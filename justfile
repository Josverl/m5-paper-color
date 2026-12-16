# SPDX-License-Identifier: MIT

set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

root := justfile_directory()
results := root / "build/test-results"
firmware_dir := root / "build/M5STACK_PAPERCOLOR-romfs"
romfs_dir := root / "romfs"
unsafe_tests := '(extmod/machine_(i2s_rate|spi_rate|uart.*|pulse|mem_backup.*)|ports/esp32/(esp32_rmt|partition_ota))\.py$'
[private]
default:
    @just --list

# Build only; does not access USB.
build jobs="4":
    make firmware JOBS={{ quote(jobs) }}

# Verify and write firmware; use the board's stable /dev/serial/by-path port.
flash port: _firmware-checksum
    esptool --chip esp32s3 --port {{ quote(port) }} --after watchdog-reset write-flash --flash-mode keep --flash-size keep --flash-freq keep 0x0 {{ quote(firmware_dir / "firmware.bin") }}

# Build and replace ROMFS on the selected board with the staged files.
romfs port:
    mpremote connect {{ quote(port) }} resume romfs deploy {{ quote(romfs_dir) }}

# Build and replace ROMFS on the selected board with the staged files.
romfs-py port:
    mpremote connect {{ quote(port) }} resume romfs --no-mpy deploy {{ quote(romfs_dir) }}

# Erase the selected board's entire flash. (destructive operation)
erase-flash port:
    esptool --chip esp32s3 --port {{ quote(port) }} erase-flash

# Use only if the confirmed board remains in ROM download mode.
leave-bootloader port:
    esptool --chip esp32s3 --port {{ quote(port) }} --before no-reset --after watchdog-reset --no-stub chip-id

# Install the MicroPython unittest package.
test-setup port:
    mpremote connect {{ quote(port) }} resume mip install unittest

# Run the default upstream stable suite with board-unsafe cases excluded.
test-upstream port run="upstream":
    mkdir -p {{ quote(results / run) }}
    cd lib/micropython/tests && uv run --project {{ quote(root) }} --locked python -u run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / run) }} --exclude {{ quote(unsafe_tests) }} 2>&1 | tee {{ quote(results / run / "console.log") }}

# Approved SD/display/audio lifecycle test; press B during refresh. Never deploys.
test-bundle port run:
    mkdir -p {{ quote(results / run) }}
    cd lib/micropython/tests && uv run --project {{ quote(root) }} --locked python -u run-tests.py --trace-output --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / run) }} {{ quote(root / "tests/bundle.py") }} 2>&1 | tee {{ quote(results / run / "console.log") }}

# Run board-specific hardware integration checks; no output rails are enabled.
test-board port:
    mkdir -p {{ quote(results / "board") }}
    uv run --locked python -u lib/micropython/tests/run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / "board") }} --test-dirs tests/board 2>&1 | tee {{ quote(results / "board/console.log") }}

# Run both upstream and board tests.
test port: (test-upstream port) (test-board port)

[private]
_firmware-checksum:
    cd {{ quote(firmware_dir) }} && sha256sum --check SHA256SUMS
