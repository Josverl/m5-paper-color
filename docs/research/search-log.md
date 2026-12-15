# Search coverage and limitations

Research date: **2026-12-15**. This is a bounded discovery pass, not an exhaustive
inventory of every fork or a claim that all linked projects were built.

## Method

1. Identify C151 from the existing project description and official product page.
2. Read the vendor hardware manual, power guide, and UiFlow2 tutorial.
3. Extract the official three-sheet V0.5 schematic to check component identities.
4. Search the web and GitHub, GitLab, Codeberg by exact board and peripheral names.
5. Search CheckMIM and follow package sources, including maintenance status.
6. Inspect relevant source files, clone selected repositories as shallow pinned
   submodules, and document uncertainty separately from confirmed facts.

## Coverage

| Service | Queries / route | Useful results and limitations |
| --- | --- | --- |
| Vendor/web | PaperColor C151; EL040EF1 / ED2208; SHT4x; RX8130CE; ES7210; AW8737A | Board manual, schematic, power guide, manufacturer documents; full public panel programming datasheet not verified |
| GitHub CLI | Repository searches for `M5PaperColor`, `micropython sht4x`, `micropython RX8130`, `micropython es8311`, `micropython es7210`, `EL040EF1`; direct vendor repositories and trees | Strongest exact-board driver sources are M5Stack's official libraries; exact-chip Python code can be missed by repository-name searches |
| GitLab API/web | Projects search `papercolor`; web `site:gitlab.com` with board and chip names; direct source inspection | Found exact-board Arduino application and SHT3x4x Python driver; both cloned successfully |
| Codeberg web/Git | `site:codeberg.org` with PaperColor, RX8130, SHT4x, audio names; direct repository pages and clone | Found RTC and SHT alternatives; no independent exact-board driver verified in these searches |
| Codeberg API | Public repository search for `papercolor` | Returned HTTP 429; web search and direct repository access used instead; no claim of complete API coverage |
| CheckMIM | Exact chip/family names, SD, NeoPixel, infrared | [Recorded separately](packages.md); several no-match searches still had usable sources elsewhere |

## Additional useful links, not extra submodules

| Resource | Relevance / reason not separately cloned |
| --- | --- |
| [M5_Hardware C151 structures](https://github.com/m5stack/M5_Hardware/tree/master/Products/C151_PaperColor/Structures) | Mechanical STL; the all-products hardware repository is unnecessary for driver source research |
| [Codeberg yvo/micropython-shtx](https://codeberg.org/yvo/micropython-shtx) | GPL-3.0-or-later alternative; several SHT candidates already included |
| [Changning-Li/m5papercolor-projects](https://github.com/Changning-Li/m5papercolor-projects) | Exact-board application examples; lower-level vendor drivers already included |
| [yh1224/m5papercolor-imageviewer](https://github.com/yh1224/m5papercolor-imageviewer) | Image/SD application context; not another necessary chip driver |
| [osamusg/M5PaperColor-Calendar](https://github.com/osamusg/M5PaperColor-Calendar) | Application example rather than a standalone driver |
| [Free-Ink display experiment](https://github.com/Free-Ink/freeink-sdk/blob/main/libs/display/FreeInkDisplay/src/driver/Ed2208M5Driver.cpp) | Search-discovered interrupted-refresh experiment, not adopted or hardware-validated here |
| [GitLab M5-paper-Env-Monitor](https://gitlab.com/Zac_Lloyd/m5-paper-env-monitor) | Original M5Paper application, not evidence of PaperColor hardware compatibility |

The GitLab exact-board project's README is mostly a generated template, but
its `weather_station_clean.ino` contains substantive PaperColor code. It was
therefore included, with the missing explicit license flagged.

## Trust and licensing

Original vendor specifications take precedence over third-party project claims.
Public source availability is not permission to relicense code. Keep upstream
copyright notices, check licenses before copying/porting, and resolve informal
or missing licenses with their authors. Gitlinks are references, not a claim
that every nested dependency shares the repository's top-level license.

No remote code, firmware scripts, or examples were executed. In particular,
the third-party ES8311 driver has import-time GPIO side effects documented in
the [audio notes](../peripherals/audio.md).

## Unresolved evidence

Physical board revision, complete panel programming documentation, precise
audio/AEC channel behavior, generic-MicroPython driver importability, and real
power consumption still need focused follow-up. Vendor current figures and
community runtime reports were not independently measured.

## Validation of this research snapshot

- All 86 relative links across the 15 project-authored Markdown files resolve
  in the initialized checkout.
- All 14 top-level submodule HEADs match their staged gitlinks and the snapshot
  manifest; origins match `.gitmodules`, and upstream worktrees are unchanged.
- HTTP availability checks returned 200 for 18 primary board/manual/datasheet,
  CheckMIM, and MicroPython porting-document URLs. This checks availability,
  not the technical correctness of every statement in those documents.
- Git whitespace checks passed. No firmware build, driver execution, or hardware
  testing was performed because this change collects documentation and sources.
