# SPDX-License-Identifier: MIT

include("$(PORT_DIR)/boards/manifest.py")
c_module("$(BOARD_DIR)/ed2208_native")
c_module("$(BOARD_DIR)/lvgl")
