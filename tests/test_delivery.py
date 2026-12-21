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
        "push_target": {
            "ref": "refs/heads/codex/feature",
            "task_ref": "refs/heads/codex/feature",
            "default_ref": "refs/heads/main",
            "base_ref": "refs/heads/integration",
            "protected": False,
        },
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
        self.check({**json.loads(push_example), "auto_merge": False}, 0)
        self.check(queue_example, 0)

    def test_push_requires_known_destination_and_branch_policy(self):
        facts = push()
        target = facts.pop("push_target")
        self.check(facts, 1, "push_target")
        for missing in target:
            incomplete = target.copy()
            del incomplete[missing]
            self.check({**facts, "push_target": incomplete}, 1, "push_target")
        for value in (None, [], "task", dict(target, extra=True),
                      dict(target, protected=0), dict(target, protected=None)):
            self.check({**facts, "push_target": value}, 1, "push_target")

    def test_push_cannot_target_default_or_review_base_even_if_called_a_task(self):
        for boundary in ("pr", "ready", "merge"):
            facts = {**push(), "boundary": boundary}
            target = facts["push_target"]
            self.check(facts, 0)
            for ref in ("refs/heads/main", "refs/heads/MAIN", "refs/heads/integration"):
                blocked = dict(target, ref=ref, task_ref=ref)
                self.check({**facts, "push_target": blocked}, 1, "push_target")
            trunk = "refs/heads/trunk"
            self.check({**facts, "push_target": dict(target, ref=trunk, default_ref=trunk,
                                                      task_ref=trunk)}, 1, "push_target")

    def test_push_rejects_mismatched_protected_and_ambiguous_refs(self):
        target = push()["push_target"]
        for changes in ({"ref": "refs/heads/unrelated"}, {"protected": True},
                        {"default_ref": None}, {"base_ref": "main"}):
            self.check({**push(), "push_target": {**target, **changes}}, 1, "push_target")
        for ref in ("main", "refs/tags/v1", "refs/heads/", "refs/heads/*", "refs/heads/x:y",
                    "refs/heads/foo..bar", "refs/heads/a/.b", "refs/heads/a.lock", "refs/heads/a b"):
            self.check({**push(), "push_target": dict(target, task_ref=ref, ref=ref)}, 1, "push_target")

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

    def test_optional_past_approval_does_not_require_review_again(self):
        for action in ("enqueue", "merge"):
            facts = {**merge(), "action": action}
            for key in ("base", "head"):
                old = {**facts["independent"], key: "c" * 40}
                self.check({**facts, "user_review": old}, 0)
                self.check({**facts, "user_review": old, "user_review_required": False}, 0)
                self.check({**facts, "user_review": old, "independent": old}, 1, "independent")
                self.check({**facts, "user_review": old, "platform_ready": False}, 1, "platform_ready")
                self.check({**facts, "user_review": dict(old, passed=False)}, 1, "user_review")

    def test_project_review_policy_and_sensitive_changes_require_current_pair(self):
        for key in ("permissions_changed", "persistence_changed", "user_review_required"):
            facts = {**merge(), "user_review_required": False, key: True}
            self.check(facts, 1, "user_review")
            current = facts["independent"]
            self.check({**facts, "user_review": current}, 0)
            old = dict(current, base="c" * 40)
            self.check({**facts, "user_review": old}, 1, "user_review")
        for value in (None, 0, "false"):
            self.check({**merge(), "user_review_required": value}, 1, "user_review_required")

    def test_malformed_optional_review_never_counts_as_historical_approval(self):
        review = merge()["independent"]
        for data in (None, {}, dict(review, passed=1), dict(review, base="bad"),
                     dict(review, head="z" * 40), dict(review, base=review["head"]),
                     dict(review, head="c" * 64), dict(review, revoked=True)):
            self.check({**merge(), "user_review": data}, 1, "user_review")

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
