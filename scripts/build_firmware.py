import hashlib
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parent.parent
BOARD = "M5STACK_PAPERCOLOR"
BUILD_DIR = Path("build") / f"{BOARD}-romfs"
IDF_IMAGE = (
    "espressif/idf:v5.5.6@sha256:"
    "bf72fe7a15c22849a9a94147301165a545fb8905d97c176cf748e3e4614cac84"
)


def build_in_container(jobs):
    subprocess.run(["make", "-C", "lib/micropython/mpy-cross", f"-j{jobs}"], check=True)
    # MicroPython's manifest cache does not notice removed frozen modules.
    (ROOT / BUILD_DIR / "frozen_content.c").unlink(missing_ok=True)
    command = [
        "make",
        "-C",
        "lib/micropython/ports/esp32",
        f"BOARD_DIR=/project/boards/{BOARD}",
        f"BUILD=/project/{BUILD_DIR}",
    ]
    subprocess.run([*command, "submodules"], check=True)
    subprocess.run([*command, f"-j{jobs}"], check=True)


def git_output(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def build(jobs):
    if not (ROOT / "lib/micropython/ports/esp32/Makefile").is_file():
        raise SystemExit("Initialize lib/micropython first; run make help for the command.")

    output = ROOT / BUILD_DIR
    output.mkdir(parents=True, exist_ok=True)
    cache = ROOT / "build/idf-root-components"
    cache.mkdir(parents=True, exist_ok=True)
    command = [
        "docker", "run", "--rm",
        "--user", f"{os.getuid()}:{os.getgid()}",
        "--mount", f"type=bind,src={ROOT},dst=/project",
        "--mount", f"type=bind,src={cache},dst=/opt/esp/root_managed_components",
        "--workdir", "/project",
        "--env", "HOME=/tmp",
        "--env", "CCACHE_DIR=/project/build/ccache",
        "--env", f"IDF_PY_BUILD_JOBS={jobs}",
        IDF_IMAGE, "python", "/project/scripts/build_firmware.py", "--in-container", str(jobs),
    ]
    with (output / "build.log").open("w") as log:
        process = subprocess.Popen(
            command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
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
    print(f"\nBuilt {BUILD_DIR}/firmware.bin\n{checksum}", end="")


if __name__ == "__main__":
    in_container = len(sys.argv) > 1 and sys.argv[1] == "--in-container"
    jobs = int(sys.argv[2] if in_container else sys.argv[1])
    if jobs < 1:
        raise SystemExit("Build jobs must be a positive number.")
    if in_container:
        build_in_container(jobs)
    else:
        build(jobs)
