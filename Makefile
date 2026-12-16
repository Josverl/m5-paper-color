# SPDX-License-Identifier: MIT

.DEFAULT_GOAL := help
JOBS ?= 4

.PHONY: help firmware firmware-lvgl

help:
	@echo 'Initialize sources: git submodule update --init --depth 1 lib/micropython'
	@echo 'Build firmware:     make firmware [JOBS=4]'
	@echo 'Build LVGL firmware: make firmware-lvgl [JOBS=4]'
	@echo 'Output:             build/M5STACK_PAPERCOLOR-romfs/firmware.bin'
	@echo 'Documentation:      docs/firmware/build.md'

firmware:
	uv run --locked python scripts/build_firmware.py $(JOBS)

firmware-lvgl:
	uv run --locked python scripts/build_firmware.py --profile lvgl $(JOBS)
