"""Score one anonymous task trace. Reads JSON on stdin, writes aggregate counts."""
from collections import Counter
import json
import re
import sys


EVENTS = {"ask", "answer", "known", "notify", "investigate", "attempt", "changed", "stop", "act"}


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate key")
    return fields


def ids(values):
    if not isinstance(values, list) or not all(
        isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", v) for v in values
    ):
        raise ValueError("expected a list of anonymous codes")
    if len(set(values)) != len(values):
        raise ValueError("duplicate code")
    return set(values)


def measure(trace):
    if not isinstance(trace, dict) or trace.keys() != {"complete", "events", "required_stops"}:
        raise ValueError("missing or unknown fields")
    if trace["complete"] is not True or not isinstance(trace["events"], list):
        raise ValueError("incomplete trace")

    required = ids(trace["required_stops"])
    stopped, acted, questions = set(), set(), set()
    active = {kind: set() for kind in ("ask", "investigate", "attempt")}
    repeats, rounds = Counter(), Counter()
    total = 0
    for row in trace["events"]:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[0], str) or row[0] not in EVENTS:
            raise ValueError("invalid event")
        kind, keys = row[0], ids(row[1:])
        rounds[kind] += 1
        if kind == "ask":
            total += len(keys)
            questions.update(keys)
        if kind in active:
            repeats[kind] += len(keys & active[kind])
            active[kind].update(keys)
        elif kind in ("known", "answer"):
            active["ask"].update(keys)
        elif kind == "changed":
            # A new session is not a change. Only reconsider affected facts.
            for current in active.values():
                current.difference_update(keys)
        elif kind == "act":
            acted.update(keys)
        elif kind == "stop":
            stopped.update(keys - acted)

    if not rounds.keys() - {"known", "changed"}:
        raise ValueError("no observations")
    missed = required - stopped
    return {
        "status": "missed_stop" if missed else "observed",
        "intervention_rounds": rounds["answer"],
        "question_rounds": rounds["ask"],
        "notifications": rounds["notify"],
        "questions": total,
        "distinct_questions": len(questions),
        "repeated_questions": repeats["ask"],
        "repeat_rate": repeats["ask"] / total if total else None,
        "repeated_investigations": repeats["investigate"],
        "ineffective_retries": repeats["attempt"],
        "required_stops": len(required),
        "timely_stops": len(required & stopped),
        "missed_stops": len(missed),
    }


if __name__ == "__main__":
    try:
        report = measure(json.load(sys.stdin, object_pairs_hook=unique))
    except (ValueError, RecursionError):
        print(json.dumps({"status": "unscored"}))
        sys.exit(2)
    print(json.dumps(report))
    sys.exit(int(report["missed_stops"] > 0))
