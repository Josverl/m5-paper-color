set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

python := env("PYTHON", "python3")
esptool_python := env("ESPTOOL_PYTHON", python)
root := justfile_directory()
results := root / "build/test-results"
unsafe_tests := '(extmod/machine_(i2s_rate|spi_rate|uart.*|pulse|mem_backup.*)|ports/esp32/(esp32_rmt|partition_ota))\.py$'

default:
    @just --list

# Build only; does not access USB.
build jobs="4":
    make firmware JOBS={{ quote(jobs) }}

# Verify the built image before writing it. Does not erase the whole chip.
flash port: _firmware-checksum
    {{ quote(esptool_python) }} -m esptool --chip esp32s3 --port {{ quote(port) }} write-flash --flash-mode keep --flash-size keep --flash-freq keep 0x0 build/M5STACK_PAPERCOLOR/firmware.bin

# Destructive: back up the confirmed board before explicitly invoking this.
erase-flash port:
    {{ quote(esptool_python) }} -m esptool --chip esp32s3 --port {{ quote(port) }} erase-flash

# Use only if the confirmed board remains in ROM download mode.
leave-bootloader port:
    {{ quote(esptool_python) }} -m esptool --chip esp32s3 --port {{ quote(port) }} --before no-reset --after watchdog-reset --no-stub chip-id

# Install/replace only /lib/unittest.py from the pinned local dependency.
test-setup port:
    mpremote connect {{ quote(port) }} resume exec "import os; os.mkdir('/lib') if 'lib' not in os.listdir('/') else None" + fs cp lib/micropython/lib/micropython-lib/python-stdlib/unittest/unittest/__init__.py :/lib/unittest.py + exec "import unittest; print('unittest ready')"

# Run the default upstream stable suite with board-unsafe cases excluded.
test-upstream port:
    mkdir -p {{ quote(results / "upstream") }}
    cd lib/micropython/tests && {{ quote(python) }} -u run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / "upstream") }} --exclude {{ quote(unsafe_tests) }} 2>&1 | tee {{ quote(results / "upstream/console.log") }}

# Run board-specific hardware integration checks; no output rails are enabled.
test-board port:
    mkdir -p {{ quote(results / "board") }}
    {{ quote(python) }} -u lib/micropython/tests/run-tests.py --test-instance {{ quote("port:" + port) }} --jobs 1 --result-dir {{ quote(results / "board") }} --test-dirs tests/board 2>&1 | tee {{ quote(results / "board/console.log") }}

test port: (test-upstream port) (test-board port)

[private]
_firmware-checksum:
    cd build/M5STACK_PAPERCOLOR && sha256sum --check SHA256SUMS
