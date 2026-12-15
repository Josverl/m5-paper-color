# Agent Instructions

## Working principles

- Be concise and to the point, in code, documentation, and responses.
- Use the simplest solution that does the job. Do not add verbose scripts,
  scaffolding, configuration layers, or tooling without a concrete need.
- Read the existing code and reuse established tools and patterns before adding
  new ones. Keep changes focused on the request.
- Respect decisions and approvals already given in the conversation. Do not
  reintroduce rejected complexity or ask for the same approval again. Ask when
  the target, scope, or risk changes.

## MicroPython and embedded code

- Less is more. Balance functionality against RAM, flash, startup time, and
  device limitations; avoid unnecessary allocations, dependencies, and layers.
- Prefer existing MicroPython drivers and APIs over custom implementations.
  Keep modules small and compatible with the target runtime, not just CPython.
- Keep ROMFS build and deployment independent of firmware flashing. Do not
  rebuild or reflash firmware when a ROMFS update is sufficient.
- Prefer straightforward, documented commands and default argument values that
  match the existing project configuration; do not invent new defaults. Avoid
  wrapper chains, speculative fallbacks, and dense shell or Python one-liners.

## Verification

- Test before claiming completion. Proof beats assumptions.
- Run the smallest relevant tests or build checks. For device-dependent changes,
  verify on the target hardware when available and authorized; host-only checks
  do not prove that flashing, imports, or peripherals work.
- Test meaningful behavior and failure cases, not implementation details or
  trivial assertions that create maintenance overhead.
- Report what was actually tested, the result, and anything unverified or
  blocked. Never present an attempted command as a successful outcome.
- Use existing device-write approval within its stated scope. Do not impose
  redundant backup steps when the user has confirmed a backup and authorized
  overwrite; obtain approval for destructive work outside that scope.

## Tools and safety

- `mpremote` must be available directly on `PATH`. Invoke it as `mpremote`, not
  through `uv run`, `uvx`, or another fallback. If missing, report the requirement
  instead of installing it or working around it.
- Prefer native tool features, such as `mpremote mip install`, over manual
  copying and directory scaffolding.
- Use non-interactive commands and disable pagers. For approved file operations,
  use explicit non-interactive flags (`cp -f`, `mv -f`, `rm -f`); keep deletion
  narrowly scoped.
- Preserve unrelated work. Do not reset, revert, stage, or commit another
  contributor's changes.

## Commits and handoff

- Commit completed, verified work atomically with clear descriptions. Do not let
  unrelated changes pile up uncommitted. Honor explicit instructions not to
  commit, and stage only the files belonging to the change.
- Do not push code or sync remote task data without approval.
- Keep the handoff brief: what changed, verification results, and remaining work.

## Task tracking

Use Beads for durable project tasks and shared project memory. Follow the
[Beads skill](.agents/skills/beads/SKILL.md) for commands, storage, and handoff;
keep that workflow out of these core instructions.
