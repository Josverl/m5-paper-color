set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

root := justfile_directory()
results := root / "build/test-results"
firmware_dir := root / "build/M5STACK_PAPERCOLOR-romfs"
romfs_dir := root / "romfs"
romfs_image := root / "build/papercolor.romfs"
unsafe_tests := '(extmod/machine_(i2s_rate|spi_rate|uart.*|pulse|mem_backup.*)|ports/esp32/(esp32_rmt|partition_ota))\.py$'

default:
    @just --list

# Build only; does not access USB.
build jobs="4":
    make firmware JOBS={{ quote(jobs) }}

# The firmware partition layout requires a verified backup before migration.
flash port acknowledgement: _firmware-checksum
    test {{ quote(acknowledgement) }} = I_HAVE_BACKED_UP_AND_APPROVE_PARTITION_MIGRATION || { echo 'Partition migration acknowledgement required; see docs/firmware/romfs.md' >&2; exit 1; }
    uv run --locked esptool --chip esp32s3 --port {{ quote(port) }} write-flash --flash-mode keep --flash-size keep --flash-freq keep 0x0 {{ quote(firmware_dir / "firmware.bin") }}

# Build the entire staged image as-is; .py files are not implicitly compiled.
romfs-build:
    mkdir -p build
    uv run --locked mpremote romfs --no-mpy --output {{ quote(romfs_image) }} build {{ quote(romfs_dir) }}

# Replace ROMFS on the selected board with the staged files.
romfs-deploy port:
    uv run --locked mpremote connect {{ quote(port) }} resume romfs --no-mpy deploy {{ quote(romfs_dir) }}

# Destructive: back up the confirmed board before explicitly invoking this.
erase-flash port:
    uv run --locked esptool --chip esp32s3 --port {{ quote(port) }} erase-flash

# Use only if the confirmed board remains in ROM download mode.
leave-bootloader port:
    uv run --locked esptool --chip esp32s3 --port {{ quote(port) }} --before no-reset --after watchdog-reset --no-stub chip-id

# Install/replace only /lib/unittest.py from the pinned local dependency.
test-setup port:
    uv run --locked mpremote connect {{ quote(port) }} resume run scripts/create_device_lib.py + fs cp lib/micropython/lib/micropython-lib/python-stdlib/unittest/unittest/__init__.py :/lib/unittest.py + exec "import unittest; print('unittest ready')"

# Run the default upstream stable suite with board-unsafe cases excluded.
test-upstream port:
    mkdir -p {{ quote(results / "upstream") }}
    cd lib/micropython/tests && uv run --project {{ quote(root) }} --locked python -u run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / "upstream") }} --exclude {{ quote(unsafe_tests) }} 2>&1 | tee {{ quote(results / "upstream/console.log") }}

# Run board-specific hardware integration checks; no output rails are enabled.
test-board port:
    mkdir -p {{ quote(results / "board") }}
    uv run --locked python -u lib/micropython/tests/run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / "board") }} --test-dirs tests/board 2>&1 | tee {{ quote(results / "board/console.log") }}

test port: (test-upstream port) (test-board port)

[private]
_firmware-checksum:
    cd {{ quote(firmware_dir) }} && sha256sum --check SHA256SUMS
