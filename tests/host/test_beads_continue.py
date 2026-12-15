import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import beads_continue


class BeadsContinueTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.state = Path(self.directory.name)
        self.event = {"sessionId": "session-one", "stop_hook_active": False}
        self.issues = [
            {"id": "test-low", "title": "Low priority", "priority": 4},
            {"id": "test-high", "title": "High priority", "priority": 1},
        ]

    def decide(self, issues=None, head="commit-one"):
        with patch.object(
            beads_continue, "output",
            side_effect=[json.dumps(self.issues if issues is None else issues), head],
        ):
            return beads_continue.decide(self.event, self.state)

    def test_selects_priority_and_stops_when_queue_is_empty(self):
        result = self.decide()
        self.assertEqual(result["decision"], "block")
        self.assertIn("test-high (High priority)", result["reason"])
        self.event["stop_hook_active"] = True
        self.assertEqual(self.decide([]), {"decision": "allow"})

    def test_stalled_queue_pauses_and_new_prompt_resets(self):
        self.decide()
        self.event["stop_hook_active"] = True
        self.assertEqual(self.decide()["decision"], "block")
        with contextlib.redirect_stderr(io.StringIO()) as warning:
            self.assertEqual(self.decide(), {"decision": "allow"})
        self.assertIn("paused", warning.getvalue())
        self.event["stop_hook_active"] = False
        self.assertEqual(self.decide()["decision"], "block")

    def test_commit_or_queue_progress_resets_stall_counter(self):
        self.decide()
        self.event["stop_hook_active"] = True
        self.decide()
        self.assertEqual(self.decide(head="commit-two")["decision"], "block")
        self.assertEqual(self.decide(self.issues[:1])["decision"], "block")

    def test_sessions_do_not_share_stall_counters(self):
        self.decide()
        self.event["stop_hook_active"] = True
        self.decide()
        self.event["sessionId"] = "session-two"
        self.assertEqual(self.decide()["decision"], "block")

    def test_subagent_does_not_start_queue(self):
        self.event["agentId"] = "child"
        with patch.object(beads_continue, "output") as output:
            self.assertEqual(
                beads_continue.decide(self.event, self.state), {"decision": "allow"},
            )
        output.assert_not_called()

    def test_beads_failures_and_invalid_output_are_not_treated_as_empty_queue(self):
        for result in ("invalid json", "{}", "null"):
            with (
                self.subTest(result=result),
                patch.object(beads_continue, "output", return_value=result),
                self.assertRaises(ValueError),
            ):
                beads_continue.decide(self.event, self.state)
        with (
            patch.object(
                beads_continue, "output",
                side_effect=subprocess.CalledProcessError(1, ["bd", "ready"]),
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            beads_continue.decide(self.event, self.state)
