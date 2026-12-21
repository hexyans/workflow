"""Suggest one non-overlapping batch from a snapshot. No writes, claims or execution."""
from graphlib import CycleError, TopologicalSorter
import json
import re
import sys
import unicodedata


def require(condition, error):
    if not condition:
        raise ValueError(error)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate_key")
    return result


def label(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", value)


def path_key(value):
    require(isinstance(value, str) and value.isprintable() and not set(value) & set(r"\:*?[]"),
            "invalid_paths")
    folded = unicodedata.normalize("NFD", value).casefold()
    parts = unicodedata.normalize("NFC", folded).removesuffix("/").split("/")
    require(not set(parts) & {"", ".", "..", ".git"}, "invalid_paths")
    return "/".join(parts) + "/"


def conflicts(first, second):
    return bool(first["resources"] & second["resources"]) or any(
        a.startswith(b) or b.startswith(a) for a in first["paths"] for b in second["paths"]
    )


def validate(data):
    require(isinstance(data, dict) and set(data) == {"tasks", "limit"}
            and isinstance(data["tasks"], list), "invalid_input")
    require(type(data["limit"]) is int and data["limit"] > 0, "invalid_limit")
    tasks = {}
    for item in data["tasks"]:
        require(isinstance(item, dict) and label(item.get("id"))
                and item.get("status") in ("todo", "running", "failed", "paused", "done")
                and not item.keys() - {"id", "status", "needs", "paths", "resources"}, "invalid_task")
        name = item["id"]
        require(name not in tasks, "duplicate_id")
        require(isinstance(item.get("paths"), list) and item["paths"], "invalid_paths")
        for field in ("needs", "resources"):
            values = item.get(field, [])
            require(isinstance(values, list) and all(map(label, values))
                    and len(values) == len(set(values)), "invalid_task")
        tasks[name] = {"status": item["status"], "needs": item.get("needs", []),
                       "paths": set(map(path_key, item["paths"])),
                       "resources": {v.casefold() for v in item.get("resources", [])}}
    deps = {name: task["needs"] for name, task in tasks.items()}
    require(all(dep in tasks for group in deps.values() for dep in group), "missing_dependency")
    TopologicalSorter(deps).prepare()
    return tasks


def suggest(data):
    tasks = validate(data)
    held, batch, blocked = [], [], {}
    for name, task in tasks.items():
        state = task["status"]
        waiting = [dep for dep in task["needs"] if tasks[dep]["status"] != "done"]
        if state in ("running", "done"):
            require(not waiting, "unfinished_dependency")
        if state in ("running", "failed"):
            require(not any(conflicts(task, tasks[i]) for i in held), "active_conflict")
            held.append(name)
        if state == "failed":
            blocked[name] = {"handoff": True}
        elif state == "paused":
            blocked[name] = {"paused": True}
        elif waiting:
            blocked[name] = {"needs": waiting}

    for name, task in tasks.items():
        if task["status"] != "todo" or name in blocked:
            continue
        busy = [i for i in held + batch if conflicts(task, tasks[i])]
        if busy:
            blocked[name] = {"conflicts": busy}
        elif len(held) + len(batch) >= data["limit"]:
            blocked[name] = {"capacity": True}
        else:
            batch.append(name)
    return {"batch": batch, "held": held, "blocked": blocked}


if __name__ == "__main__":
    try:
        result = suggest(json.load(sys.stdin, object_pairs_hook=unique))
    except (CycleError, ValueError, RecursionError) as exc:
        error = "cycle" if isinstance(exc, CycleError) else "invalid_input"
        print(json.dumps({"error": str(exc) if type(exc) is ValueError else error}))
        sys.exit(2)
    print(json.dumps(result))
