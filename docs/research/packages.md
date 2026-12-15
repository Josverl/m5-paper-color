# CheckMIM package scan

Scanned **2026-12-15** using [CheckMIM](https://checkmim.com/), then followed
matching entries to their original source. CheckMIM is a discovery index, not
proof of board compatibility or an exhaustive list of MicroPython code.

| Search | Observed result | Decision |
| --- | --- | --- |
| [sht4](https://checkmim.com/?q=sht4) | One entry: [MicroPython_SHT4X](https://checkmim.com/packages/jposada202020+MicroPython_SHT4X), MIT, archived/deprecated | Include canonical source as historical reference; prefer examining vendor Python first |
| [rx8130](https://checkmim.com/?q=rx8130) | No indexed package | Exact-chip driver found separately on Codeberg |
| [es8311](https://checkmim.com/?q=es8311) | No indexed package | GitHub candidate found separately; not a board-safe drop-in |
| [es7210](https://checkmim.com/?q=es7210) | No indexed package | Use vendor board callback as initial porting reference |
| [m5pm1](https://checkmim.com/?q=m5pm1) | No indexed package | Pure-Python implementation found inside UiFlow2 source |
| [ed2208](https://checkmim.com/?q=ed2208) | No indexed package | Exact-panel C++ reference in M5GFX |
| [el040](https://checkmim.com/?q=el040) | No indexed package | Same display alias; no standalone package verified |
| [papercolor](https://checkmim.com/?q=papercolor) | No indexed package | Vendor firmware support exists outside this package index |
| [sdcard](https://checkmim.com/?q=sdcard) | [sdcard](https://checkmim.com/packages/sdcard), MIT, human-reviewed entry | Official MicroPython library candidate |
| [neopixel](https://checkmim.com/?q=neopixel) | Official [neopixel](https://checkmim.com/packages/neopixel), plus grid/examples/framebuffer packages | Use the simple driver or built-in firmware module; two LEDs do not require a grid library |
| [infrared](https://checkmim.com/?q=infrared) | No indexed package for this query | Independent forge search found `micropython_ir`; this query does not rule out differently named entries |

Refreshed on **2026-12-15**: `sht4` still returned one result, and the
`MicroPython_SHT4X` entry remains MIT but marked archived and deprecated.

## Source traceability

- CheckMIM SHT4x points to
  [jposada202020/MicroPython_SHT4X](https://github.com/jposada202020/MicroPython_SHT4X).
  The upstream explicitly states that it is no longer supported. The checked-out
  [canonical submodule](../../upstream/micropython/micropython-sht4x)
  retains its `package.json` and source.
- CheckMIM SD points to the
  [official SD driver](../../upstream/micropython/micropython-lib/micropython/drivers/storage/sdcard).
- CheckMIM NeoPixel points to the
  [official LED driver](../../upstream/micropython/micropython-lib/micropython/drivers/led/neopixel).

The SD and NeoPixel entries document `mpremote mip install sdcard` and
`mpremote mip install neopixel`. These commands were **not run**: no board was
connected or modified. First check whether the chosen firmware already includes
the required modules, and review board rail/pin configuration.

## Repeatable discovery method

Search exact part numbers and family names in CheckMIM before implementing a
driver, follow the original repository, inspect maintenance and license status,
and compare dependencies and electrical assumptions with this board. If no
package is indexed, continue with vendor sources and all three forges.
