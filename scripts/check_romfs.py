import sys
from pathlib import Path


def main():
    image = Path(sys.argv[1])
    try:
        if image.stat().st_size > 1024 * 1024:
            raise SystemExit("ROMFS image exceeds partition")
        with image.open("rb") as file:
            if file.read(3) != b"\xd2\xcd\x31":
                raise SystemExit("Invalid ROMFS image")
    except OSError as error:
        raise SystemExit(f"Cannot read ROMFS image: {error}") from error


if __name__ == "__main__":
    main()
