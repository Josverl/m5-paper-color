# Pinned upstream reference sources

These are **Git submodules**, not copied driver implementations. Initial research
snapshot: **2026-12-15**. No upstream source has been patched or run.

The separate [lib/micropython](../lib/micropython) submodule is the active firmware
build source, initially pinned to upstream master commit
`52a96d352d6e8ff8a50bca72203e54b404bf6bbe` (MIT). It is not a fifteenth research
reference under this directory. See the [build guide](../docs/firmware/build.md);
the reference snapshots below remain independent of the build.

## Layout

- [m5stack/](m5stack): official board libraries, firmware, and MicroPython fork.
- [micropython/](micropython): official packages and selected Python references.
- [sensirion/](sensirion): manufacturer SHT4x C driver.
- [codeberg/](codeberg): exact-chip RTC driver.
- [gitlab/](gitlab): sensor and exact-board application references.
- [community/](community): independent PaperColor integration.

## Snapshot manifest

The Git index gitlinks are authoritative. License labels below describe the
top-level or relevant source, not a complete dependency license audit.

| Local submodule | Original repository | Pinned commit | License / qualification |
| --- | --- | --- | --- |
| [M5GFX](m5stack/M5GFX) | [GitHub](https://github.com/m5stack/M5GFX) | `504242a08f9f0518455596316cd83e92c66aeb10` | MIT top-level; LovyanGFX-derived panel files carry FreeBSD notices |
| [M5Unified](m5stack/M5Unified) | [GitHub](https://github.com/m5stack/M5Unified) | `fb20bf98cf73416bf15e004cd4b2237972900f7d` | MIT |
| [M5PM1](m5stack/M5PM1) | [GitHub](https://github.com/m5stack/M5PM1) | `315d2899c863ae34b59197392b9f4c59490751ef` | MIT |
| [M5PaperColor-UserDemo](m5stack/M5PaperColor-UserDemo) | [GitHub](https://github.com/m5stack/M5PaperColor-UserDemo) | `884a7b7ebe1d5f1ca55c0dc4864f7708636677ea` | MIT; nested library revisions are separate |
| [uiflow-micropython](m5stack/uiflow-micropython) | [GitHub](https://github.com/m5stack/uiflow-micropython) | `a61a29409f09f1f4bebae05e15c4bd6dcc4956b6` | MIT top-level; check bundled components individually |
| [micropython-lib](micropython/micropython-lib) | [GitHub](https://github.com/micropython/micropython-lib) | `aad98b7a124cf8246663626010bc96024ec490ab` | Relevant SD/NeoPixel sources are MIT |
| [micropython_ir](micropython/micropython_ir) | [GitHub](https://github.com/peterhinch/micropython_ir) | `014231c2cb0358694bc9c713e87ce28655a24462` | MIT |
| [micropython-sht4x](micropython/micropython-sht4x) | [GitHub canonical source](https://github.com/jposada202020/MicroPython_SHT4X) | `965affca6e488b7336a5e1f095044e7225a08740` | MIT; archived/deprecated, CheckMIM result |
| [Micropython-ES8311-Library](micropython/Micropython-ES8311-Library) | [GitHub](https://github.com/raptor09010/Micropython-ES8311-Library) | `d1b688e57b110f0ab210d0e6b89ed0ea41dea05d` | MIT; incompatible import-time GPIO9 output, reference only |
| [embedded-i2c-sht4x](sensirion/embedded-i2c-sht4x) | [GitHub](https://github.com/Sensirion/embedded-i2c-sht4x) | `1b6d7148a704618ff5fdedf3b13247f5cdc3f5e5` | BSD-3-Clause |
| [rx8130ce-micropython](codeberg/rx8130ce-micropython) | [Codeberg](https://codeberg.org/easytarget/rx8130ce-micropython) | `d3a8e1e47f4f7dec9c15b08751cb4e91e36889fb` | BSD-3-Clause; import/API caveats in RTC notes |
| [sht3x4x](gitlab/sht3x4x) | [GitLab](https://gitlab.com/thiesw/sht3x4x) | `9ce9e773889b3b26f18dc3c0db3cf6575c5d3f3b` | Informal free-use statement in README, not a standard license |
| [m5papercolor](gitlab/m5papercolor) | [GitLab](https://gitlab.com/derek-group4474749/m5papercolor) | `6924a08e4b6e7a574262256517d661e004449896` | No explicit license found; inspection reference, obtain permission before reuse |
| [m5stack-papercolor-esphome](community/m5stack-papercolor-esphome) | [GitHub](https://github.com/PFalko/m5stack-papercolor-esphome) | `b29a7d95cc2f9d6ea7ee902b8a4b1d0d16e919f1` | MIT; community board-integration reference |

## Fetch and inspect

Run from the root of this repository:

```sh
git submodule update --init --depth 1
git submodule status
```

There is deliberately **no `--recursive`** here. Factory firmware and UiFlow2
contain nested submodules, including different M5GFX/M5Unified revisions and a
MicroPython tree. Those are not needed to read the selected driver source.
Uninitialized nested submodules are expected in this research checkout.

If explicitly building the factory demo, its own instructions require:

```sh
git -C upstream/m5stack/M5PaperColor-UserDemo submodule update --init --recursive
```

Builds and flashing are separate work. The factory demo README currently
specifies ESP-IDF v5.5.1; follow the instructions belonging to its pinned version.
The independently pinned top-level libraries are **not** a tested, mutually
compatible firmware dependency set and do not replace its nested dependencies.

## Updating references intentionally

```sh
git -C upstream/m5stack/M5GFX fetch origin
git -C upstream/m5stack/M5GFX checkout --detach <reviewed-commit>
git add upstream/m5stack/M5GFX
```

Review the change and update this manifest and any affected research notes.
Do not use a blanket `git submodule update --remote` as a reproducible build.
Shallow clones may need an additional fetch if an older pinned commit is not
available locally.

Adding submodules stages their gitlinks and [.gitmodules](../.gitmodules).
No parent commit or push is performed automatically; include both metadata and
gitlinks when the project owner chooses to commit.
