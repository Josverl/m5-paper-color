# Optional display frameworks

Research: **2026-12-16**, updated after native backend and packed bridge
qualification. Native drawing and nano-gui have device evidence; LVGL remains
experimental with its results and outstanding checks recorded below.
Beads holds implementation tasks and their acceptance evidence.

## Recommendation

Keep the ED2208 protocol, pixel conversion, SPI transfers and waveform control
in **C/C++**. First qualify a thin external MicroPython binding around the
existing M5GFX panel implementation. Do not port the protocol to Python or adopt
the whole UiFlow2 firmware to obtain `M5.Lcd`.

Use four layers:

1. **Native driver:** panel protocol, waveform/timing, BUSY, supported refresh
   modes and safe power lifecycle.
2. **Framebuffer bridge:** predictable format, geometry, palette, buffer lifetime
   and explicit commit/completion, shared by all frontends.
3. **Small built-in drawing API:** reuse native `framebuf` primitives and only a
   few application-specific drawing helpers; no GUI dependency.
4. **Optional adapters:** nano-gui through ROMFS, LVGL at firmware-build time.

Evaluate in that order: native framebuffer plus minimal application widgets,
**nano-gui**, then **LVGL**, and only consider porting MicroPython bindings for
**u8g2 if measurements show RAM is the dominant constraint**. Do not start a
binding port preemptively. Retain the micro-gui research below as a secondary
input-enabled option, not the first implementation target.

No optional framework should be imported, started or required by the baseline
board module. Only one frontend owns the display at a time. Treat all adapters
as experimental until tested. This panel's approximately 15-30-second refresh
makes dashboards, readers and deliberately committed pages more realistic than
an animated interactive GUI.

## Evidence and candidate revisions

These inspected snapshots underpin the selected pins; candidate rows do not
imply adoption or qualification.

| Component | Source evidence | Consequence |
| --- | --- | --- |
| Exact panel | [M5GFX `504242a`](https://github.com/m5stack/M5GFX/blob/504242a08f9f0518455596316cd83e92c66aeb10/src/lgfx/v1/panel/Panel_ED2208.inl) | Existing C++ implementation, BGR888 PSRAM framebuffer, native six-color conversion, upload, BUSY and sleep handling |
| nano-gui | [README at `7de5e22`](https://github.com/peterhinch/micropython-nano-gui/blob/7de5e22a54ad8790f35eb62206920ba62556f395/README.md), [driver contract](https://github.com/peterhinch/micropython-nano-gui/blob/7de5e22a54ad8790f35eb62206920ba62556f395/DRIVERS.md), [refresh source](https://github.com/peterhinch/micropython-nano-gui/blob/7de5e22a54ad8790f35eb62206920ba62556f395/gui/core/nanogui.py) | Lightweight, display-only widgets over an actual `FrameBuffer`; application explicitly calls `refresh(device)`, which calls `device.show()` |
| micro-gui | [README at `0d2e07f`](https://github.com/peterhinch/micropython-micro-gui/blob/0d2e07f2a971b6bbef68cae8593653286783ce83/README.md), especially sections 3 and 10 | Python library, three-button support; documented e-paper support is limited to a different panel with faster partial refresh |
| micro-gui writer | [`writer.py`](https://github.com/peterhinch/micropython-micro-gui/blob/0d2e07f2a971b6bbef68cae8593653286783ce83/gui/core/writer.py) | Checks `isinstance(device, framebuf.FrameBuffer)`; a duck-typed native display wrapper alone is insufficient |
| micro-gui refresh | [`Screen.auto_refresh`](https://github.com/peterhinch/micropython-micro-gui/blob/0d2e07f2a971b6bbef68cae8593653286783ce83/gui/core/ugui.py) | Continuously calls refresh; detects `do_refresh`, `complete` and `lock_mode`; e-paper and granular `lock_mode` cannot be combined |
| Official LVGL binding | [README](https://github.com/lvgl/lv_binding_micropython/blob/032dda4b7e8419702a4b9c4c8748a4d85d51be61/README.md), [external-module CMake](https://github.com/lvgl/lv_binding_micropython/blob/032dda4b7e8419702a4b9c4c8748a4d85d51be61/micropython.cmake) | An isolated optional build now compiles on the existing pins with local CMake/API compatibility glue; [artifact evidence and the open device gate](../firmware/build.md#optional-lvgl-build-profile-experimental) are documented separately |
| Matching LVGL | [`c033a98`, version 9.3.0](https://github.com/lvgl/lvgl/blob/c033a98afddd65aaafeebea625382a94020fe4a7/lv_version.h) | The inspected binding's LVGL gitlink; pin both together rather than mixing arbitrary releases or v8 examples |
| Alternative LVGL stack | [lvgl-micropython `d2d2646`](https://github.com/lvgl-micropython/lvgl_micropython/blob/d2d26467fa4cb9e99e569d899709043d086f7a6f/README.md) | Separate binding/build system with MicroPython as a dependency; not interchangeable with official binding instructions |
| u8g2 | [README at `761f68c`](https://github.com/olikraus/u8g2/blob/761f68c0858aa370b4361d81ab8c4c452e76582e/README.md) | Monochrome graphics/fonts; not an established ED2208 six-color driver or proof of a compatible MicroPython binding |

The [LVGL display setup documentation](https://docs.lvgl.io/master/main-modules/display/setup.html)
explains partial render buffers, flush callbacks, last-flush detection and
buffer-release notification. Its live version currently describes 9.6; verify
every API against the selected 9.3 snapshot before implementation.
Preserve upstream source licenses and attribution for every bundled component.

## Native backend and resource boundary

The current [firmware](../firmware/build.md) is upstream MicroPython
`52a96d352d6e8ff8a50bca72203e54b404bf6bbe`, ESP-IDF 5.5.6, 8 MiB PSRAM,
16 MiB flash and a 3 MiB application partition. The
[qualified native API](../peripherals/display.md#native-api) separates upload,
refresh start, cooperative BUSY completion and safe sleep/close. It retains
the M5GFX BGR888 framebuffer, validates packed input and supports all four
rotations. Conversion/upload and refresh start remain synchronous. Python
board buses are lazily owned by
[`papercolor.Board`](../../romfs/lib/papercolor.py).

The native spike/backend established these requirements:

- Whether M5GFX can be bound without M5Unified/UiFlow2, retaining the exact panel
  setup and licenses. Prefer reuse; extract a smaller C/C++ backend only for
  demonstrated integration or memory problems, not speculative savings.
- A buffer-protocol upload interface and separate upload, refresh-start,
  busy/status, bounded completion, sleep and close operations. These are
  documented in the native API. Validate dimensions, stride, format, length
  and ownership.
- One owner for the shared ESP-IDF SPI host. A Python lock around two independently
  initialized native/`machine.SPI` owners is not enough. Agree the native bus
  contract before implementing display/SD arbitration; retain injected-resource
  semantics or document the necessary change. Release the bus during panel BUSY
  when the source/hardware contract permits; never remove the active panel rail.
- VM/GC roots for native buffers and callbacks, DMA-capable allocation where
  required, and explicit cleanup and errors. Vendor `void` operations and ignored
  timeout results must not become success-shaped Python calls.
- Keep long refresh BUSY/completion waits cooperative. `task_delay` in C yields
  an RTOS task, not MicroPython `asyncio`; do not hide a 40-second BUSY wait
  behind a Python `async def`. Measure initialization, reset, conversion, upload
  and shutdown latency; synchronous native steps are acceptable for the baseline.

Use the vendor-style full refresh as the initial safe policy. The inspected
M5GFX implementation has a windowed transfer path, but explicitly notes that its
refresh takes as long as a full one. This is not evidence for fast partial
refresh on PaperColor. Do not borrow the micro-gui Waveshare waveform/LUT.

### Memory trade-offs

Calculated pixel storage at 400 x 600, excluding objects, stacks, fonts, DMA
scratch and fragmentation:

| Storage | Bytes |
| --- | ---: |
| Packed six-color native frame, 4 bits/pixel | 120,000 |
| RGB565 `framebuf` frame | 480,000 |
| Existing M5GFX BGR888 frame | 720,000 |
| One LVGL RGB565 tile, 400 x 60 | 48,000 |

A straightforward nano-gui/micro-gui RGB565 bridge plus unchanged M5GFX framebuffer
already costs **1,200,000 bytes**, before any in-flight snapshot. This may be a
reasonable first implementation on 8 MiB PSRAM; measure rather than assume.
An LVGL tile plus that same native frame starts at **768,000 bytes**.

A packed backend can reduce these costs, but is a separate native design choice.
`framebuf.GS4_HMSB` stores numeric values, not a Spectra palette. Verify nibble
order and map GUI colors explicitly to panel values `0, 1, 2, 3, 5, 6`; never
send arbitrary grayscale/LUT indices as panel colors. Account for all staging
and immutable upload storage in the measured peak. Do not mandate duplicate
full RGB frames or a double buffer without a demonstrated need.

## Native framebuffer and small drawing API

Make the GUI-free application useful first: a sensor/RTC/status page drawn with
`fill`, `pixel`, lines, rectangles, `text` and `blit`, followed by explicit
commit and bounded completion. Reuse MicroPython's C-based `framebuf`; do not
build a second graphics library, generic widget hierarchy or Python SPI driver.
Application-specific helpers should be few and driven by the actual example.
The existing button event layer can select pages without a GUI framework.

The bridge owns format/stride, six-color mapping, clipping, orientation, buffer
lifetime and stable in-flight content. Prefer packed storage if the native gate
proves its mapping; accept RGB565 only with an explicit memory trade-off. This
same surface should be reusable by nano-gui, rather than allocating another
independent display driver or framebuffer for it.

Implemented by [`Canvas`](../../romfs/lib/papercolor_framebuf.py):
`GS4_HMSB` native primitives, a 120,000-byte staging buffer, immutable commits,
one latest pending image, exact unchanged detection and caller-owned bounded
`wait()`. No GUI dependency or hidden worker is imported. The
[drawing API](../peripherals/display.md#packed-drawing-api) documents ownership,
queue draining and cancellation. The SHT40/RX8130 dashboard passed real
clipped/odd drawing, palette blit, coalescing and 60.06 unchanged seconds with
no additional refresh; the user confirmed its text, orientation and six colors.
The [report](../firmware/testing.md#packed-framebuffer-bridge-qualification-2026-12-16)
records memory samples and the measured 870 ms end-to-end maximum heartbeat gap,
without introducing a new latency gate.

## Optional nano-gui adapter: first framework

The opt-in [profile](../../profiles/nano-gui) now uses the researched
`7de5e22a54ad8790f35eb62206920ba62556f395` submodule revision.
[`color_setup.SSD`](../../profiles/nano-gui/color_setup.py) subclasses the
existing packed Canvas; it adds only nearest-six-color `rgb`, the upstream
two-entry BoolPalette and nano-gui registry setup/cleanup. It does not allocate
another full framebuffer or acquire the display merely by importing.
The first upstream `refresh()` commits the composed page rather than an
unnecessary blank waveform. All inherited commit/wait/cancellation rules apply.

Build the selected source-only ROMFS image without USB access:

```sh
git submodule update --init lib/micropython-nano-gui
python3 scripts/build_gui_romfs.py nano-gui
```

The [builder](../../scripts/build_gui_romfs.py) checks the source pin,
stages baseline plus profile in an automatically cleaned temporary directory,
and packages only BoolPalette, colors, Writer/CWriter, nano-gui, Label and
Meter, preserving the upstream MIT license. The tiny
[font interface](../../profiles/nano-gui/nanogui_font.py) reuses the firmware's
built-in 8x8 glyphs; no extra font package or differently licensed font bitmap
is bundled. The resulting source-only image is 83,598 bytes.

On the explicitly selected, idle PaperColor with the native backend installed,
deploy to the already confirmed ROMFS0 partition (this replaces its contents):

```sh
mpremote connect PORT resume romfs --partition 0 deploy build/nano-gui.romfs
mpremote connect PORT soft-reset exec "import asyncio, nanogui_demo; asyncio.run(nanogui_demo.main())"
```

[`nanogui_demo.main(rotation=1)`](../../profiles/nano-gui/nanogui_demo.py)
explicitly owns the display and the existing Buttons event layer. A/B select
previous/next sensor or clock pages; C returns to sensors. Samples are taken
on page changes, not continuously committed. The example polls inputs while an
explicit application task drains refreshes, observes that task's errors and
drains BUSY before shutdown on cancellation. Nano-gui supplies no input owner.
The native font remains small, and a complete physical update still takes
about 15 seconds; this is deliberately not an animated GUI.

The [device qualification](../firmware/testing.md#optional-nano-gui-qualification-2026-12-16)
passed native CWriter pixel comparison, portrait/landscape label/meter drawing,
synthetic application button events, latest-only pending content, 60 unchanged
seconds, explicit timeout/cancellation and complete-example safe shutdown.
Physical button presses and new visual GUI inspection were not performed;
they remain part of whole-profile qualification `.23`, not implied by the
automated results. Memory/startup and ~1-second instrumented heartbeat maxima
are recorded, not hidden behind a sub-100-ms claim.

Nothing from this profile is staged in baseline `romfs`. Restore a separately
built baseline ROMFS image to remove nano-gui entirely. The existing GUI-free
Canvas/dashboard need no optional package.

### Adapter design constraints

Provide a thin `color_setup.py` for the shared `FrameBuffer` subclass, with
`width`, `height`, `rgb`, a CWriter-compatible two-entry palette and `show`.
Deploy only the selected nano-gui core, fonts and widgets through ROMFS. Its
writer and refresh functions require a real `FrameBuffer` instance.

Nano-gui is **display-only**: it does not supply button navigation or an input
event loop. Keep A/B/C handling in the existing application button layer, update
widget values, then deliberately call `refresh(device)` to compose the page.
That function calls `show` even when no objects are pending, so application
change/commit gating is still required; an empty widget queue is not proof that
a physical refresh is necessary.

Keep `show` and asynchronous completion behavior compatible with the selected
e-paper contract. An asynchronous upload must retain/freeze its source and
provide an explicit wait/status/error path. Do not make synchronous widget
rendering block the VM for the full waveform. Prove labels, a graph/status
indicator and page selection, without adding micro-gui merely for buttons.

## micro-gui: researched secondary option

Use an actual `framebuf.FrameBuffer` subclass, initially RGB565 for simplest
compatibility if packed mapping is not proven. Supply `width`, `height`, `rgb`, a CWriter-compatible two-entry
palette, `show`, `async do_refresh(split)`, a `complete` event and safe shutdown.
This thin Python class renders and coordinates; it does not drive the panel.

The adapter/application must gate physical refresh using deliberate commits and
the upstream refresh lock where appropriate. Unchanged content must not trigger
another waveform just because `Screen.auto_refresh` loops. Native drawing
methods such as `blit` bypass Python `pixel` overrides, so those overrides alone
cannot provide reliable dirty tracking. Prefer explicit commit gating; if
automatic change detection is needed, use exact native comparison.

Honor the upstream lock/event semantics: `complete` means the panel actually
finished, not merely that data was copied. Surface timeouts/cancellation to the
owner rather than leaving an unnoticed background exception or claiming success.
Freeze or snapshot the in-flight image; the refresh lock alone does not prevent
every GUI drawing operation while waiting.

Map A/B/C to previous/select/next with one input owner. The existing
[`papercolor_buttons`](../../romfs/lib/papercolor_buttons.py) event layer is not
automatically an upstream `Pushbutton`. Prefer a small supported input adapter;
otherwise explicitly release it before using the GUI's button implementation.
Do not install competing debounce/IRQ owners. Document how focus changes and
pending input behave while the visible display is still refreshing.

This is not currently scheduled as a separate implementation task. Revisit only
if application-level input plus nano-gui is insufficient and the much slower
panel interaction is acceptable.

## Optional LVGL adapter (experimental)

[`LVDisplay`](../../profiles/lvgl/lib/papercolor_lvgl.py) implements the pinned
official LVGL9.3 display/group/keypad API over the shared packed Canvas.
Its single 48,000-byte RGB565 render tile is copied synchronously by the
[native converter](../peripherals/display.md#native-rgb565-tile-conversion).
Only the last tile completes a composition. Every callback acknowledges
buffer reuse exactly once, including errors; errors are retained and raised
by the application, not treated as physical refresh completion.

Build firmware and ROMFS independently:

```sh
python3 scripts/build_firmware.py --profile lvgl 4
python3 scripts/build_gui_romfs.py lvgl
```

Install the exact optional firmware using the approved device-flashing
procedure. On that selected, idle board, deploy the separate ROMFS image:

```sh
mpremote connect PORT resume romfs --partition 0 deploy build/lvgl.romfs
mpremote connect PORT soft-reset exec "import asyncio, lvgl_demo; asyncio.run(lvgl_demo.main())"
```

The source-only ROMFS is 63,766 bytes and includes no nano-gui files.
[`lvgl_demo.main(rotation=1)`](../../profiles/lvgl/lvgl_demo.py) composes
SHT40/RTC text, a humidity bar, two focusable buttons and six swatches.
Animations are disabled. A/B map to previous/next and C to enter through the
existing Buttons queues; no second IRQ/input owner or touch driver is added.

Call `tick()` on the VM thread to process LVGL timers/input. It returns whether
input changed, but never starts a panel waveform. `commit()` forces complete
dirty-tile rendering and calls the shared Canvas commit. `await wait()` drains
physical active/latest images; unchanged commits do not refresh. Drawing and
callbacks remain on the VM thread while the native waveform runs.

The bridge owns its Canvas/backend. Injected Buttons remain caller-owned.
`close()` refuses physical BUSY before deleting GUI or owned input resources;
it does not deinitialize another client's global LVGL runtime. Cancel and
await the application task so its cleanup can drain the raw Canvas even after
a stored GUI error. A timeout is never permission to cut panel power.

The optional firmware clears the binding's heap roots/initialization flags
at each VM start. This is necessary because ESP32 soft reset discards the GC
heap without clearing those registered flags. It leaves native panel ownership
and BUSY safeguards unchanged: close clients before resetting.

The [hardware report](../firmware/testing.md#optional-lvgl-flush-adapter-qualification-2026-12-16)
records composition, clipping, callbacks, keypad selection, concurrent SD,
coalescing, unchanged-content checks and a discovered soft-reset regression.
New human visual/physical-button checks remain in whole-profile `.23`.
Compatible declarations for the pinned native LVGL API are unavailable;
optional Python `ty check` is not clean. On 2026-12-16 the project owner
accepted this documented external-binding typing limitation for `.22`;
it is not a successful type check. No fake replacement stubs or suppression
annotations are supplied. The profile remains experimental until whole-profile
qualification `.23`, including human visual and physical-button checks.

Restore the native-only firmware and a separately built baseline ROMFS to
remove LVGL completely. Neither optional Python profile is copied into baseline
`romfs`.

### Design constraints

First prove the official external-module build on the current firmware pins in
a **separate build directory/profile**. Configure only needed widgets/fonts.
Check generated bindings, native callbacks, allocator/GC roots, USB, ROMFS and
the actual application partition headroom. Do not silently repartition or replace
upstream MicroPython. Consider the alternative binding stack only after recording
a concrete blocker, with its own build instructions and explicit scope decision.

The [minimal official-binding build](../firmware/build.md#optional-lvgl-build-profile-experimental)
now fits without repartitioning. Keep build-gate results distinct from
adapter runtime results and remaining whole-profile qualification.

Start with one partial RGB565 draw buffer and a native retained image:

1. Copy/convert every dirty rectangle into staging storage in C/C++.
2. Notify LVGL when its draw buffer is reusable. `lv_display_flush_ready` is
   **not** proof that the panel finished refreshing.
3. Detect the last rendered tile using the selected version's last-flush API.
   Publish only complete, application-committed images, not individual tiles.
4. Coalesce physical updates to one active refresh and at most one latest pending
   image. Prevent staging writes from tearing an upload; keep LVGL input/timer
   processing alive throughout BUSY.

Partial **rendering** does not imply partial **panel refresh**. Disable animations,
blinking cursors and similar continuous invalidation in initial examples.
Map A/B/C through a keypad/encoder-style input group; touch is not required.
Run MicroPython and LVGL callbacks on the VM thread, never directly from an
ISR or a foreign worker task.

## u8g2: only if RAM measurements justify it

First measure the native backend, framebuffer bridge and representative
application, including native/DMA allocation and GC peaks. Investigate u8g2 only
if required applications cannot meet an agreed RAM budget and simpler measures
(packed storage, fewer fonts/widgets, eliminating duplicate frames) are
insufficient. Record that evidence before opening a binding-port task.

A 400 x 600 monochrome full frame is 30,000 bytes, and paged drawing can reduce
renderer storage further. Neither removes the ED2208 backend's retained
six-color frame or its full-waveform requirements automatically. A binding port
would reuse the native backend and need an explicit monochrome-to-panel mapping;
it must not silently replace six-color support or issue one physical refresh per
page. No compatible binding or exact-panel support has been established here.

## Delivery gates in Beads

Beads is authoritative for scheduling, status and acceptance:

| Bead | Scope and dependencies |
| --- | --- |
| `m5paco-b5l.18` | This research and plan revision; no implementation/device writes |
| `m5paco-b5l.19` | Native backend/build/buffer/SPI contract spike, using existing firmware, board ownership and PMIC work |
| `m5paco-b5l.9` | Shared native/Python SPI arbitration after `.19`; existing SD task `.10` stays downstream |
| `m5paco-b5l.11` | Native ED2208 bring-up after `.19` and `.9`, replacing the Python-first plan |
| `m5paco-b5l.24` | Shared framebuffer bridge and useful GUI-free drawing API after `.11` |
| `m5paco-b5l.20` | Optional nano-gui adapter after `.24` and existing buttons `.3` |
| `m5paco-b5l.21` | Optional LVGL build viability after `.19`; evaluate after the native/nano-gui path, without inventing a technical dependency |
| `m5paco-b5l.22` | LVGL flush/input integration after `.21`, `.24` and `.3` |
| `m5paco-b5l.23` | Optional-profile qualification after `.20`, `.22` and the baseline bundle `.17` |

Existing sleep task `.16` still waits for the native display and SD work.
Baseline bundle `.17` also waits for the GUI-free drawing API `.24`, but does
**not** acquire optional GUI prerequisites. Each
framework can be reported/shipped independently; unfinished optional support
must remain explicitly experimental.

Future acceptance includes at least three full refresh/sleep/reset cycles, all
six colors, nibble/byte order, orientation and clipped/odd rectangles. Target
zero extra physical refreshes during 60 unchanged seconds and at most one latest
pending image during BUSY. The earlier **100 ms** maximum `asyncio` heartbeat
gap is **not a baseline acceptance gate**. The completed
[`.27` phase measurements](../firmware/testing.md#phase-level-responsiveness-measurements-2026-12-16)
separate ~126 ms upload, ~365 ms refresh-start and ~506 ms complete commits.
Default button polling also costs ~26 ms; its existing timestamped API avoids
the repeated import. No production optimization was adopted without a
demonstrated application budget. Exercise
allocation failure, BUSY timeout, cancellation, SD coexistence, button handling,
safe sleep and absence of optional dependencies.

The original research performed no device writes. Subsequent `.11` native
backend and `.24` packed-bridge qualification used approved PaperColor hardware;
see the linked build/testing reports. Application/bridge updates use ROMFS
alone; adding native LVGL still requires its opt-in firmware image.
