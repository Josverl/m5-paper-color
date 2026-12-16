# SPDX-License-Identifier: MIT

import argparse
import hashlib
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = "M5STACK_PAPERCOLOR"
IDF_IMAGE = "espressif/idf:v5.5.6@sha256:bf72fe7a15c22849a9a94147301165a545fb8905d97c176cf748e3e4614cac84"


def build_dir(profile):
    suffix = "-romfs" if profile == "native" else f"-{profile}"
    return Path("build") / f"{BOARD}{suffix}"


def build_in_container(profile, jobs):
    output = build_dir(profile)
    subprocess.run(["make", "-C", "lib/micropython/mpy-cross", f"-j{jobs}"], check=True)
    # MicroPython's generated caches do not reliably notice removed frozen or C modules.
    for generated in (
        "frozen_content.c",
        "genhdr/compressed.collected",
        "genhdr/compressed.collected.hash",
        "genhdr/compressed.data.h",
        "genhdr/compressed.split",
        "genhdr/qstr.split",
        "genhdr/qstr.i.last",
        "genhdr/qstrdefs.collected.h",
        "genhdr/qstrdefs.collected.h.hash",
        "genhdr/qstrdefs.generated.h",
        "genhdr/qstrdefs.preprocessed.h",
        "genhdr/moduledefs.split",
        "genhdr/moduledefs.collected",
        "genhdr/moduledefs.collected.hash",
        "genhdr/moduledefs.h",
        "genhdr/root_pointers.split",
        "genhdr/root_pointers.collected",
        "genhdr/root_pointers.collected.hash",
        "genhdr/root_pointers.h",
    ):
        (ROOT / output / generated).unlink(missing_ok=True)
    for generated_dir in ("compress", "module", "qstr", "root_pointer"):
        shutil.rmtree(ROOT / output / "genhdr" / generated_dir, ignore_errors=True)
    command = [
        "make",
        "-C",
        "lib/micropython/ports/esp32",
        f"BOARD_DIR=/project/boards/{BOARD}",
        f"BUILD=/project/{output}",
    ]
    if profile != "native":
        command.append(f"BOARD_VARIANT={profile}")
    subprocess.run([*command, "submodules"], check=True)
    subprocess.run([*command, f"-j{jobs}"], check=True)


def git_output(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def build(profile, jobs):
    if not (ROOT / "lib/micropython/ports/esp32/Makefile").is_file():
        raise SystemExit("Initialize lib/micropython first; run make help for the command.")

    output_dir = build_dir(profile)
    output = ROOT / output_dir
    output.mkdir(parents=True, exist_ok=True)
    cache = ROOT / "build/idf-root-components"
    cache.mkdir(parents=True, exist_ok=True)
    command = [
        "docker",
        "run",
        "--rm",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--mount",
        f"type=bind,src={ROOT},dst=/project",
        "--mount",
        f"type=bind,src={cache},dst=/opt/esp/root_managed_components",
        "--workdir",
        "/project",
        "--env",
        "HOME=/tmp",
        "--env",
        "CCACHE_DIR=/project/build/ccache",
        "--env",
        f"IDF_PY_BUILD_JOBS={jobs}",
        IDF_IMAGE,
        "python",
        "/project/scripts/build_firmware.py",
        "--in-container",
        "--profile",
        profile,
        str(jobs),
    ]
    with (output / "build.log").open("w") as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert process.stdout is not None
        for line in process.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
        if process.wait():
            raise SystemExit(f"Firmware build failed; see {output / 'build.log'}")

    firmware = output / "firmware.bin"
    if not firmware.is_file() or firmware.stat().st_size == 0:
        raise SystemExit(f"Firmware build did not produce {firmware}")
    info = (
        f"board={BOARD}\n"
        f"profile={profile}\n"
        f"micropython_commit={git_output('-C', 'lib/micropython', 'rev-parse', 'HEAD')}\n"
        f"micropython_describe={git_output('-C', 'lib/micropython', 'describe', '--always', '--dirty')}\n"
        f"project_commit={git_output('rev-parse', 'HEAD')}\n"
        f"idf_image={IDF_IMAGE}\n"
        f"built_at_utc={datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
        f"\nProject changes:\n{git_output('status', '--short')}\n"
        f"\nMicroPython changes:\n{git_output('-C', 'lib/micropython', 'status', '--short')}\n"
    )
    (output / "build-info.txt").write_text(info, encoding="utf-8")
    checksum = f"{hashlib.sha256(firmware.read_bytes()).hexdigest()}  firmware.bin\n"
    (output / "SHA256SUMS").write_text(checksum, encoding="utf-8")
    print(f"\nBuilt {output_dir}/firmware.bin\n{checksum}", end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-container", action="store_true")
    parser.add_argument("--profile", choices=("native", "lvgl"), default="native")
    parser.add_argument("jobs", type=int)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("jobs must be positive")
    if args.in_container:
        build_in_container(args.profile, args.jobs)
    else:
        build(args.profile, args.jobs)
