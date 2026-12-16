# PaperColor research

Research date: **2026-12-15**. Target: **M5Stack PaperColor, C151**.

These are original research summaries with links to upstream documentation,
not mirrors of vendor manuals. Submodules preserve selected source snapshots.
The research notes below are source-based. Separately recorded
[firmware testing](firmware/testing.md) identifies what has actually been
verified on a physical board and what remains untested.

## Reading order

1. [Board identity and hardware inventory](hardware/board.md)
2. [GPIO, buses, I2C addresses, and power-control pins](hardware/pinout.md)
3. [Schematics, datasheets, and mechanical files](hardware/datasheets.md)
4. Peripheral notes:
   [power](peripherals/power.md),
   [display](peripherals/display.md),
   [SHT40](peripherals/sht40.md),
   [RTC](peripherals/rtc.md),
   [audio](peripherals/audio.md),
   [I/O and storage](peripherals/io-and-storage.md)
5. [Driver and firmware catalog](software/drivers.md)
   and [optional display frameworks](software/display-frameworks.md)
6. [CheckMIM package scan](research/packages.md) and
   [search coverage, exclusions, and limitations](research/search-log.md)
7. [Submodules, licenses, and pinned revisions](../upstream/README.md)

For custom firmware, see the [build guide](firmware/build.md) and external
[PaperColor board definition](../boards/M5STACK_PAPERCOLOR).
For regression/peripheral coverage, runnable recipes, and measured results, see
the [testing approach](firmware/testing.md).
For the ongoing flashing investigation, see the
[draft USB bootloader bug report](research/usb-bootloader-flashing-bug.md).

## Evidence conventions

- **Vendor-confirmed:** stated in M5Stack documentation or the linked schematic.
- **Source-confirmed:** present in the pinned source; not a claim that we ran it.
- **Candidate:** potentially reusable, but requires adaptation and device tests.
- **Not found:** no match in the searches recorded on this date; not proof that
  no implementation exists.

Prefer the official schematic and exact-board code over generic ESP32 examples.
The [source snapshot table](../upstream/README.md) fixes the code revisions;
external documentation and branch links may change.

## Scope

This pass covers onboard peripherals and the Grove interface, not every possible
Grove accessory. It adds references, not firmware changes, device flashing,
dependency installation, or driver implementation. Use Beads for substantial
follow-up implementation/research work, not individual link checks.
