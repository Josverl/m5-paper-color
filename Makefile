SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

BOARD := M5STACK_PAPERCOLOR
BUILD_DIR := build/$(BOARD)-romfs
IDF_IMAGE := espressif/idf:v5.5.6@sha256:bf72fe7a15c22849a9a94147301165a545fb8905d97c176cf748e3e4614cac84
JOBS ?= 4

.PHONY: help firmware

help:
	@printf '%s\n' \
		'Initialize sources: git submodule update --init --depth 1 lib/micropython' \
		'Build firmware:     make firmware [JOBS=4]' \
		'Output:             $(BUILD_DIR)/firmware.bin' \
		'Documentation:      docs/firmware/build.md'

firmware:
	@test -f lib/micropython/ports/esp32/Makefile || { \
		echo 'Initialize lib/micropython first; run make help for the command.' >&2; exit 1; }
	@mkdir -p "$(BUILD_DIR)" build/idf-root-components
	docker run --rm \
		--user "$$(id -u):$$(id -g)" \
		--mount "type=bind,src=$(CURDIR),dst=/project" \
		--mount "type=bind,src=$(CURDIR)/build/idf-root-components,dst=/opt/esp/root_managed_components" \
		--workdir /project \
		--env HOME=/tmp \
		--env CCACHE_DIR=/project/build/ccache \
		--env IDF_PY_BUILD_JOBS=$(JOBS) \
		"$(IDF_IMAGE)" \
		bash -eu -o pipefail -c '\
			make -C lib/micropython/mpy-cross -j$(JOBS); \
			make -C lib/micropython/ports/esp32 \
				BOARD_DIR=/project/boards/$(BOARD) \
				BUILD=/project/$(BUILD_DIR) submodules; \
			make -C lib/micropython/ports/esp32 -j$(JOBS) \
				BOARD_DIR=/project/boards/$(BOARD) \
				BUILD=/project/$(BUILD_DIR)' \
		2>&1 | tee "$(BUILD_DIR)/build.log"
	@test -s "$(BUILD_DIR)/firmware.bin"
	@{ \
		printf 'board=%s\n' "$(BOARD)"; \
		printf 'micropython_commit=%s\n' "$$(git -C lib/micropython rev-parse HEAD)"; \
		printf 'micropython_describe=%s\n' "$$(git -C lib/micropython describe --always --dirty)"; \
		printf 'project_commit=%s\n' "$$(git rev-parse HEAD)"; \
		printf 'idf_image=%s\n' "$(IDF_IMAGE)"; \
		printf 'built_at_utc=%s\n' "$$(date -u +%FT%TZ)"; \
		printf '\nProject changes:\n'; \
		git status --short; \
		printf '\nMicroPython changes:\n'; \
		git -C lib/micropython status --short; \
	} > "$(BUILD_DIR)/build-info.txt"
	@cd "$(BUILD_DIR)" && sha256sum firmware.bin > SHA256SUMS
	@printf '\nBuilt %s/firmware.bin\n' "$(BUILD_DIR)"
	@cat "$(BUILD_DIR)/SHA256SUMS"
