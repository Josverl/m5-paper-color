# SPDX-License-Identifier: MIT

"""Build the opt-in source-only nano-gui ROMFS image without opening USB."""

import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = "7de5e22a54ad8790f35eb62206920ba62556f395"
FILES = (
    "drivers/boolpalette.py",
    "gui/core/colors.py",
    "gui/core/writer.py",
    "gui/core/nanogui.py",
    "gui/widgets/label.py",
    "gui/widgets/meter.py",
)


def main():
    source = ROOT / "lib/micropython-nano-gui"
    revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    if revision != PIN:
        raise RuntimeError("nano-gui source does not match the qualified pin")
    output = ROOT / "build/nano-gui.romfs"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="papercolor-nano-gui-") as directory:
        stage = Path(directory) / "romfs"
        shutil.copytree(ROOT / "romfs", stage, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(ROOT / "profiles/nano-gui", stage, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for name in FILES:
            target = stage / "lib" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        shutil.copyfile(source / "LICENSE", stage / "NANO_GUI_LICENSE.txt")
        subprocess.run(["mpremote", "romfs", "--no-mpy", "--output", str(output), "build", str(stage)], check=True)


if __name__ == "__main__":
    main()
