"""Continue the ready Beads queue when the Copilot agent finishes a turn."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent


def output(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True, timeout=10).strip()


def decide(event, state_dir):
    if event.get("agentId"):
        return {"decision": "allow"}

    issues = json.loads(output(
        "bd", "ready", "--json", "--brief", "--exclude-type=epic", "--limit=0",
    ))
    if not isinstance(issues, list):
        raise ValueError("bd ready must return a JSON array")
    if not issues:
        return {"decision": "allow"}

    snapshot = {
        "ready": sorted(issue["id"] for issue in issues),
        "head": output("git", "rev-parse", "HEAD"),
    }
    session = hashlib.sha256(event["sessionId"].encode()).hexdigest()
    state_file = state_dir / f"{session}.json"
    previous = {}
    if event["stop_hook_active"] and state_file.exists():
        previous = json.loads(state_file.read_text())
    stalled = previous.get("stalled", 0) + 1 if previous.get("snapshot") == snapshot else 0
    state_dir.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps({"snapshot": snapshot, "stalled": stalled}))
    if stalled >= 2:
        print(
            "Beads continuation paused: ready task IDs and HEAD have not changed "
            "across two continued turns. Resolve the blocker, then send a new prompt.",
            file=sys.stderr,
        )
        return {"decision": "allow"}

    issue = min(issues, key=lambda item: (item["priority"], item["id"]))
    return {
        "decision": "block",
        "reason": (
            "Continue working through the ready Beads queue one task at a time. "
            "Follow AGENTS.md and the beads skill. Finish and verify your current "
            "task before starting another. Otherwise inspect and atomically claim "
            f'{issue["id"]} ({issue["title"]}); recheck readiness before claiming. '
            "Implement the task, run meaningful checks, commit only its verified "
            "changes atomically, then close it with the verification result. "
            "If blocked, record the blocker and mark the task blocked; select another "
            "ready task. Do not close unverified work. Respect user stop/pause requests "
            "and all approval boundaries; request missing approval instead of retrying. "
            "Do not push or sync remote task data. Continue until no ready non-epic "
            "tasks remain."
        ),
    }


if __name__ == "__main__":
    try:
        decision = decide(json.load(sys.stdin), ROOT / "build" / "beads-hook")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(f"Beads continuation hook failed: {error}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(decision))
