"""Exercise preference resolution without reading a real project or writing a config."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/workflow-develop"
SCRIPT = SKILL / "scripts/preferences.py"
DEFAULTS = {"autonomy": "balanced", "notifications": "milestones", "checkpoints": "session"}


class Preferences(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.project = Path(home.name) / "sample"
        self.project.mkdir()
        self.config = self.project / ".workflow/config.json"

    def run_tool(self, *args, root=None, invalid=False):
        p = subprocess.run(
            [sys.executable, "-B", SCRIPT, "--root", root or self.project, *args],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(p.returncode, 2 if invalid else 0, p.stderr)
        if invalid:
            self.assertEqual(p.stdout, "")
            self.assertNotIn("PRIVATE", p.stderr)
        else:
            return json.loads(p.stdout)

    def test_missing_config_uses_defaults_without_creating_anything(self):
        self.assertEqual(self.run_tool(), DEFAULTS)
        self.assertFalse(list(self.project.iterdir()))
        self.run_tool(root=self.project / "missing", invalid=True)
        self.config.parent.mkdir()
        self.config.write_text("{}")
        self.assertEqual(self.run_tool(), DEFAULTS)

    def test_override_is_per_call_and_local_does_not_start_saving(self):
        self.config.parent.mkdir()
        original = '{"autonomy":"collaborative","checkpoints":"local"}'
        self.config.write_text(original)
        self.assertEqual(self.run_tool("--autonomy", "autonomous", "--notifications", "decisions",
                                       "--checkpoints", "session"),
                         {**DEFAULTS, "autonomy": "autonomous", "notifications": "decisions"})
        self.assertEqual(self.run_tool(), {**DEFAULTS, **json.loads(original)})
        self.assertEqual(self.config.read_text(), original)
        self.assertEqual(set(self.project.rglob("*")), {self.config.parent, self.config})

    def test_unsafe_settings_rejected_even_with_override(self):
        self.config.parent.mkdir()
        for data in (b'{"autonomy":"autonomous","delivery":"merge"}',
                     b'{"notifications":"verbose","notifications":"decisions"}',
                     b'{"notifications":"mute"}', b'{"checkpoints":true}',
                     b'{"autonomy":null}', b'{"autonomy":[]}', b"[]", b"PRIVATE", b"\xff", b"{}" + b" " * 16384):
            with self.subTest(data=data):
                self.config.write_bytes(data)
                self.run_tool("--autonomy", "autonomous", invalid=True)

    def test_repeated_options_cannot_override_a_risk_or_scope(self):
        self.run_tool("--event", "risk", "--event", "routine", invalid=True)
        self.run_tool("--checkpoints", "session", "--checkpoints", "local", invalid=True)

    def test_symlinks_and_non_regular_files_rejected(self):
        alias = self.project.parent / "linked"
        alias.symlink_to(self.project, target_is_directory=True)
        self.run_tool(root=alias, invalid=True)
        self.config.parent.symlink_to(self.project.parent, target_is_directory=True)
        self.run_tool(invalid=True)
        self.config.parent.unlink()
        self.config.parent.mkdir()
        target = self.project.parent / "other.json"
        self.config.symlink_to(target)
        self.run_tool(invalid=True)
        target.write_text('{"autonomy":"autonomous"}')
        self.run_tool(invalid=True)
        self.config.unlink()
        self.config.mkdir()
        self.run_tool(invalid=True)

    def check_event(self, event, level, action, *args):
        result = self.run_tool("--event", event, *args)
        self.assertEqual((result["level"], result["action"]), (level, action))

    def test_notifications_change_only_optional_updates(self):
        for mode in ("verbose", "milestones", "decisions"):
            with self.subTest(mode=mode):
                args = ("--notifications", mode)
                progress = "update" if mode == "verbose" else "silent"
                milestone = "silent" if mode == "decisions" else "update"
                self.check_event("routine", "L0", "silent", *args)
                self.check_event("progress", "L1", progress, *args)
                self.check_event("milestone", "L1", milestone, *args)
                self.check_event("finding", "L2", "defer", *args)
                self.check_event("decision", "L3", "ask", *args)
                self.check_event("risk", "L4", "stop", *args)
                self.check_event("complete", "L1", "report", *args)

    def test_unconfirmed_plan_and_risks_are_independent(self):
        self.check_event("plan", "L1", "update")
        self.check_event("plan", "L1", "silent", "--notifications", "decisions")
        self.check_event("plan", "L0", "silent", "--autonomy", "autonomous")
        quiet = ("--notifications", "decisions")
        self.check_event("plan", "L3", "ask", "--autonomy", "collaborative", *quiet)
        self.check_event("risk", "L4", "stop", "--autonomy", "autonomous", *quiet)
        self.check_event("decision", "L3", "ask", "--autonomy", "autonomous", *quiet)

    def test_product_questions_and_routine_work_across_preferences(self):
        for autonomy in ("collaborative", "balanced", "autonomous"):
            for notifications in ("verbose", "milestones", "decisions"):
                with self.subTest(autonomy=autonomy, notifications=notifications):
                    args = ("--autonomy", autonomy, "--notifications", notifications)
                    self.check_event("routine", "L0", "silent", *args)
                    self.check_event("decision", "L3", "ask", *args)
