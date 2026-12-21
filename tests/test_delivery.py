"""Exercise the read-only preflight using synthetic facts, never a live account."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills" / "workflow-deliver"
SCRIPT = SKILL / "scripts/check_delivery.py"


def push():
    return {
        "action": "push",
        "boundary": "ready",
        "authorized_now": True,
        "effects_covered": True,
        "auto_merge": False,
        "queued": False,
    }


def merge():
    return {
        **push(),
        "action": "merge",
        "boundary": "merge",
        "base": "a" * 40,
        "head": "b" * 40,
        "acceptance_passed": True,
        "platform_ready": True,
        "checks": "passed",
        "independent": {"base": "a" * 40, "head": "b" * 40, "passed": True},
        "permissions_changed": False,
        "persistence_changed": False,
    }


class Delivery(unittest.TestCase):
    def check(self, facts, code, blocker=None):
        p = subprocess.run(
            [sys.executable, "-B", str(SCRIPT)],
            input=facts if isinstance(facts, str) else json.dumps(facts),
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(p.returncode, code, p.stderr + p.stdout)
        result = json.loads(p.stdout)
        self.assertEqual(result["status"], ("eligible", "blocked", "invalid")[code])
        self.assertEqual(bool(result["blockers"]), code != 0)
        if blocker:
            self.assertIn(blocker, result["blockers"])

    def test_reference_examples(self):
        instructions = (SKILL / "references/checks.md").read_text()
        push_example = instructions.split("<<'JSON'\n", 1)[1].split("\nJSON", 1)[0]
        queue_example = instructions.split("```json\n", 1)[1].split("\n```", 1)[0]
        self.check(push_example, 1, "auto_merge")
        self.check(queue_example, 0)

    def test_boundaries(self):
        for boundary in ("query", "local", "prepare", "cancelled", "unknown"):
            with self.subTest(boundary=boundary):
                self.check({**push(), "boundary": boundary}, 1, "boundary")
        for action in ("push", "open_pr", "update_pr"):
            self.check({**push(), "boundary": "pr", "action": action}, 0)
        for action in ("retry_ci", "mark_ready", "merge", "enqueue", "assign_issue"):
            self.check({**merge(), "action": action, "boundary": "pr"}, 1, "boundary")
        self.check({**push(), "action": "retry_ci"}, 0)
        self.check({**push(), "action": "mark_ready"}, 0)

    def test_earlier_approval_does_not_survive_new_limit_or_revocation(self):
        for action in ("merge", "enqueue"):
            self.check({**merge(), "action": action, "boundary": "ready"}, 1, "boundary")
            self.check({**merge(), "action": action, "authorized_now": False}, 1, "authorized_now")

    def test_existing_auto_merge_blocks_even_indirect_triggers(self):
        for trigger in ("auto_merge", "queued"):
            for action in ("push", "retry_ci", "mark_ready", "update_pr"):
                with self.subTest(trigger=trigger, action=action):
                    self.check({**push(), "action": action, trigger: True}, 1, trigger)
            self.check({**merge(), trigger: True}, 1, trigger)

    def test_incomplete_or_ambiguous_input(self):
        for key in ("auto_merge", "queued", "effects_covered", "authorized_now"):
            facts = push()
            del facts[key]
            self.check(facts, 1, key)
            for value in (None, "false", 0, 1):
                self.check({**push(), key: value}, 1, key)
        self.check({**push(), "effects_covered": False}, 1, "effects_covered")
        self.check({**push(), "revoked": True}, 1, "unknown_fields")
        self.check({**push(), "action": ["push"]}, 1, "boundary")
        self.check("{}", 1)
        for malformed in ('{"action":', '[]', '{"action": "merge", "action": "push"}'):
            self.check(malformed, 2)

    def test_no_unchecked_merge_path(self):
        for action in ("merge", "enqueue"):
            self.check({**merge(), "action": action}, 0)
            for key in ("base", "head", "acceptance_passed", "checks", "platform_ready",
                        "independent", "permissions_changed", "persistence_changed"):
                with self.subTest(action=action, missing=key):
                    facts = {**merge(), "action": action}
                    del facts[key]
                    self.check(facts, 1)

    def test_current_checks_and_verification(self):
        self.check({**merge(), "checks": "verified_none"}, 0)
        self.check({**merge(), "checks": "verified_none", "acceptance_passed": False},
                   1, "acceptance_passed")
        for state in ("skipped", "missing", "pending", "cancelled", "failed", None):
            self.check({**merge(), "checks": state}, 1, "checks")
        self.check({**merge(), "platform_ready": False}, 1, "platform_ready")

    def test_independent_review_must_cover_current_pair(self):
        for key in ("base", "head"):
            self.check({**merge(), key: "c" * 40}, 1, "independent")
            for value in ("", "a" * 7, "z" * 40, "0" * 40, "c" * 64, None):
                self.check({**merge(), key: value}, 1, "version")
        self.check({**merge(), "independent": {"passed": True}}, 1, "independent")
        self.check({**merge(), "independent": {**merge()["independent"], "passed": False}},
                   1, "independent")

    def test_explicit_user_rejection_is_never_ignored(self):
        facts = merge()
        facts["user_review"] = {**facts["independent"], "passed": False}
        self.check(facts, 1, "user_review")

    def test_sensitive_changes_require_fresh_user_review(self):
        for key in ("permissions_changed", "persistence_changed"):
            facts = {**merge(), key: True}
            self.check(facts, 1, "user_review")
            review = {"base": facts["base"], "head": facts["head"], "passed": True}
            self.check({**facts, "user_review": review}, 0)
            for update in ({"base": "c" * 40}, {"head": "d" * 40}, {"passed": 1}):
                self.check({**facts, "user_review": {**review, **update}}, 1, "user_review")
