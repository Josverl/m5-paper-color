# ROMFS build

Build the ROMFS-enabled firmware and a separate driver image:

```sh
just build
just romfs-build
```

`just build` writes firmware to `build/M5STACK_PAPERCOLOR-romfs/`.
`just romfs-build` packages the contents of [romfs/](../../romfs/) into
`build/papercolor.romfs`, replacing the previous image. Put drivers in
`romfs/lib/`; `.py` and `.mpy` files are included as-is. The image must fit
the 1 MiB ROMFS partition. A failed size check leaves an oversized image on
disk; do not use it.

The firmware build supplies `lib/micropython/mpy-cross/build/mpy-cross` for
optional compilation from the pinned MicroPython source. Any supplied `.mpy`
must be compatible with the target firmware and architecture. Record driver
source and license information, and avoid names that duplicate frozen modules
such as `papercolor`.

The [partition table](../../boards/M5STACK_PAPERCOLOR/partitions.csv) reserves
3 MiB for the application, 1 MiB for ROMFS, and the remaining space from
`0x410000` for writable VFS, preserving the NVS and PHY offsets.
`just flash PORT I_HAVE_BACKED_UP_AND_APPROVE_PARTITION_MIGRATION` writes both
images and replaces the existing ROMFS content; it does not erase the VFS.

**Builds do not flash or change the device.** This new VFS location is
incompatible with the previously flashed layout. Before any future flash,
back up the current device and review the migration and recovery procedure:
writing firmware alone does not erase or initialize old filesystem data and
can prevent USB from starting. An erase destroys existing firmware, settings
and files.

On the PaperColor, the firmware and image were flashed after a full backup and
erase. ROMFS mounted at `/rom`; source and pinned-compiler bytecode imported
across a soft reset, and a writable VFS file persisted. Replacing the ROMFS
image without reflashing the firmware also worked; the staged image was
restored afterwards. USB and the writable filesystem remained available when
the ROMFS header was erased or invalid, and the image was restored.
