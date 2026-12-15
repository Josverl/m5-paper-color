---
name: beads
description: Use when working in a repository that uses bd or Beads for durable project task tracking, issue dependencies, blocker management, multi-session handoff, or shared work memory. Trigger when the user asks to find ready work, claim or close tasks, create follow-up work, inspect blockers, recover project context, or choose between local planning and persistent project tracking.
---

# Beads

Use Beads (`bd`) for durable project tasks, dependencies, blockers, and shared
project memory. Task tracking supports implementation; it must not dominate it.
Follow the repository's `AGENTS.md` and the user's current instructions for
approval, verification, and commits.

## First Step

Run:

```bash
bd prime
```

If that prints nothing, check whether the repository has an active Beads workspace:

```bash
bd where
```

## Preferred Route

Use the `bd` CLI when shell access is available. It is the most compact and direct Beads interface.

## Core CLI Workflow

1. Find work:

```bash
bd ready
bd list --status=open
bd list --status=in_progress
```

2. Inspect before editing:

```bash
bd show <id>
```

3. Claim work atomically:

```bash
bd update <id> --claim
```

4. Create durable follow-up work when implementation reveals new tasks:

```bash
bd create "Short title" --description="Why this exists and what needs to be done" --type=task --priority=2
```

5. Close completed work:

```bash
bd close <id> --reason="Completed"
```

## What Belongs In Beads

Use Beads for:

- shared project tasks
- blockers and dependencies
- discovered follow-up work
- work that must survive thread reset, compaction, or handoff
- status that another person or agent should be able to resume

Keep transient execution details out of durable task records. Do not create
parallel task lists or ad hoc memory files.

## Storage and Sync

- Issues live in the local Dolt database at `.beads/dolt/`.
- `.beads/issues.jsonl` is a passive export, not the source of truth or sync
  protocol. Do not use `bd import` during normal operation.
- Cross-machine sync uses `bd dolt pull` and `bd dolt push` through the git
  remote's `refs/dolt/data`, separate from code under `refs/heads/*`.
- Do not introduce third-party Dolt hosting before checking the existing remote.
- Remote sync requires approval; a local task update does not authorize a push.

See the upstream [sync concepts](https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md)
for details.

## Completion and Handoff

1. Verify the actual outcome using relevant tests or build/device checks.
2. Close completed issues with a meaningful reason; leave blocked or unverified
   work open and record the blocker. Create follow-up issues when needed.
3. Check `git status` and follow `AGENTS.md` for atomic commits. Beads does not
   grant permission to stage unrelated work, push code, or sync remote data.
4. Briefly report changes, verification, issue status, and any remaining blocker.

## Rules

- Do not create markdown TODO files as the source of truth when Beads is available.
- Do not use `bd edit`; it opens an interactive editor. Use `bd update` flags instead.
- Prefer `--json` when parsing `bd` output programmatically.
- If hooks are installed, `bd prime` may already be injected. Run it manually when context is missing.
- Inspect and claim the relevant issue before implementation; update status as
  work progresses. Close it only when the work is actually complete.
- Use `bd remember "insight"` for durable project knowledge, not `MEMORY.md`.
- If a required command fails, report the exact command and error; do not claim
  that task tracking or sync succeeded.

## VS Code Continuation Hook

The workspace hook in `.github/hooks/beads.json` runs
`python3 scripts/beads_continue.py` at `agentStop`. It requires `python3`, `bd`,
and `git` on the agent host's `PATH`; Copilot CLI is not required.

- Use the **Copilot** session target in a trusted workspace. Open `/hooks` and
  confirm the workspace hook is listed. If hooks are disabled, enable
  `chat.useHooks` in VS Code **User** settings, then start a new session.
- The hook always requests another turn while `bd ready` contains non-epic tasks,
  selecting by priority. It asks the agent to finish, verify, commit, and close
  one task before claiming another; blocked work stays open.
- This applies to every root Copilot chat in this workspace, not only task chats.
  Run one queue worker at a time. Atomic claims protect against competing workers,
  but the hook does not isolate simultaneous edits in the same worktree.
- There is no task-count cap. Runtime continuation limits, cancellation, and
  approval requirements still apply; the hook does not grant tool permissions.
  Copilot documents an eight-consecutive-hook-continuation guard. If reached,
  send a new prompt to resume; this hook cannot guarantee an endless run.
- After two continued turns with unchanged ready task IDs and git `HEAD`, it
  pauses with a warning. A new user prompt resets that session's stall counter.
  Local counters live under ignored `build/beads-hook/`.
- Beads, git, or state errors are reported as hook failures, not an empty queue.
- To disable this repository hook, remove its `agentStop` entry through `/hooks`.
  The User setting `chat.useHooks: false` disables repository hooks more broadly.

Start a new chat with: "Work through ready Beads tasks one by one, following
AGENTS.md and the beads skill." Check the hook execution in that session; a
successful script test alone does not prove that the editor loaded it.
