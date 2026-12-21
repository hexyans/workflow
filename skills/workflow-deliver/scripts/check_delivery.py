"""Evaluate one proposed write from a fresh JSON snapshot. No platform access."""
import json
import re
import sys


PR = ("push", "open_pr", "update_pr")
READY = PR + ("retry_ci", "mark_ready")
MERGE = ("merge", "enqueue")
ACTIONS = {"pr": PR, "ready": READY, "merge": READY + MERGE}
FIELDS = {"boundary", "action", "authorized_now", "effects_covered", "auto_merge", "queued"}
MERGE_FIELDS = {
    "base", "head", "independent", "user_review", "permissions_changed",
    "persistence_changed", "acceptance_passed", "checks", "platform_ready",
}


def valid_version(value):
    return (isinstance(value, str) and len(value) in (40, 64)
            and re.fullmatch("[0-9a-f]+", value) is not None and value != "0" * len(value))


def reviewed(review, base, head):
    return (isinstance(review, dict) and set(review) == {"base", "head", "passed"}
            and review["base"] == base and review["head"] == head and review["passed"] is True)


def blockers(facts):
    issues = []
    action = facts.get("action")
    boundary = facts.get("boundary")
    if not isinstance(boundary, str) or action not in ACTIONS.get(boundary, ()):
        issues.append("boundary")
    if facts.keys() - FIELDS - MERGE_FIELDS:
        issues.append("unknown_fields")
    for key, expected in (("authorized_now", True), ("effects_covered", True),
                          ("auto_merge", False), ("queued", False)):
        if facts.get(key) is not expected:
            issues.append(key)
    if action not in MERGE:
        return issues

    base, head = facts.get("base"), facts.get("head")
    if not (valid_version(base) and valid_version(head) and len(base) == len(head)
            and base != head):
        issues.append("version")
    for key in ("acceptance_passed", "platform_ready"):
        if facts.get(key) is not True:
            issues.append(key)
    if facts.get("checks") not in ("passed", "verified_none"):
        issues.append("checks")
    if not reviewed(facts.get("independent"), base, head):
        issues.append("independent")
    sensitive_fields = ("permissions_changed", "persistence_changed")
    for key in sensitive_fields:
        if not isinstance(facts.get(key), bool):
            issues.append(key)
    if "user_review" in facts or any(facts.get(key) is True for key in sensitive_fields):
        if not reviewed(facts.get("user_review"), base, head):
            issues.append("user_review")
    return issues


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def main():
    try:
        facts = json.load(sys.stdin, object_pairs_hook=unique_fields)
        if not isinstance(facts, dict):
            raise ValueError("expected object")
    except (ValueError, RecursionError):
        print(json.dumps({"status": "invalid", "blockers": ["input"]}))
        return 2
    reasons = blockers(facts)
    print(json.dumps({"status": "blocked" if reasons else "eligible", "blockers": reasons}))
    return int(bool(reasons))


if __name__ == "__main__":
    sys.exit(main())
