"""Evaluate one proposed write from a fresh JSON snapshot. No platform access."""
import json
import re
import sys


PR = ("push", "open_pr", "update_pr")
READY = PR + ("retry_ci", "mark_ready")
MERGE = ("merge", "enqueue")
ACTIONS = {"pr": PR, "ready": READY, "merge": READY + MERGE}
FIELDS = {"boundary", "action", "authorized_now", "effects_covered", "auto_merge", "queued", "push_target"}
MERGE_FIELDS = {
    "base", "head", "independent", "user_review", "user_review_required", "permissions_changed",
    "persistence_changed", "acceptance_passed", "checks", "platform_ready",
}


def valid_version(value):
    return (isinstance(value, str) and len(value) in (40, 64)
            and re.fullmatch("[0-9a-f]+", value) is not None and value != "0" * len(value))


def valid_pair(base, head):
    return (valid_version(base) and valid_version(head)
            and len(base) == len(head) and base != head)


def approval(review):
    return (isinstance(review, dict) and set(review) == {"base", "head", "passed"}
            and valid_pair(review["base"], review["head"]) and review["passed"] is True)


def reviewed(review, base, head):
    return approval(review) and review["base"] == base and review["head"] == head


def branch_ref(ref):
    """Accept one full branch ref only, never a refspec, shorthand or pattern."""
    return (isinstance(ref, str) and ref.startswith("refs/heads/") and ref.isprintable()
            and not any(c.isspace() or c in "~^:?*[\\" for c in ref)
            and not any(token in ref for token in ("..", "@{"))
            and not ref.endswith(".")
            and all(part and not part.startswith(".") and not part.endswith(".lock")
                    for part in ref.split("/")))


def task_destination(target):
    refs = {"ref", "task_ref", "default_ref", "base_ref"}
    if not isinstance(target, dict) or set(target) != refs | {"protected"}:
        return False
    if target["protected"] is not False or not all(branch_ref(target[key]) for key in refs):
        return False
    excluded = {target["default_ref"].casefold(), target["base_ref"].casefold()}
    return target["ref"] == target["task_ref"] and target["ref"].casefold() not in excluded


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
    if action == "push" and not task_destination(facts.get("push_target")):
        issues.append("push_target")
    if action not in MERGE:
        return issues

    base, head = facts.get("base"), facts.get("head")
    if not valid_pair(base, head):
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
    required = facts.get("user_review_required", False)
    if not isinstance(required, bool):
        issues.append("user_review_required")
    review = facts.get("user_review")
    if required is True or any(facts.get(key) is True for key in sensitive_fields):
        if not reviewed(review, base, head):
            issues.append("user_review")
    elif "user_review" in facts and not approval(review):
        # An optional past approval adds no requirement. A rejection still blocks.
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
