"""Resolve communication preferences. This tool does not grant or execute actions."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import stat


OPTIONS = {
    "autonomy": ("balanced", "collaborative", "autonomous"),
    "notifications": ("milestones", "verbose", "decisions"),
    "checkpoints": ("session", "local"),
}
EVENTS = ("routine", "progress", "milestone", "finding", "decision", "risk", "complete", "plan")


def unique_fields(pairs):
    settings = dict(pairs)
    if len(settings) != len(pairs):
        raise ValueError("Duplicate preference")
    return settings


def read_config(root):
    """Open the config relative to directory descriptors without following links."""
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("Safe directory access unavailable")
    directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        project = os.open(root, directory)
        stack.callback(os.close, project)
        try:
            folder = os.open(".workflow", directory, dir_fd=project)
            stack.callback(os.close, folder)
            fd = os.open("config.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
        except FileNotFoundError:
            return {}
        stack.callback(os.close, fd)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Expected regular file")
        with os.fdopen(fd, "rb", closefd=False) as file:
            data = file.read(16385)
    if len(data) > 16384:
        raise ValueError("Config too large")
    values = json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(values, dict) or any(v not in OPTIONS.get(k, ()) for k, v in values.items()):
        raise ValueError("Unsupported preference")
    return values


def classify(event, autonomy, notifications):
    if event == "plan":
        event = {"collaborative": "decision", "balanced": "milestone", "autonomous": "routine"}[autonomy]
    if event in ("milestone", "progress"):
        visible = notifications == "verbose" or (notifications == "milestones" and event == "milestone")
        return "L1", "update" if visible else "silent"
    return {
        "routine": ("L0", "silent"),
        "finding": ("L2", "defer"),
        "decision": ("L3", "ask"),
        "risk": ("L4", "stop"),
        "complete": ("L1", "report"),
    }[event]


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"Duplicate option: {option_string}")
        setattr(namespace, self.dest, values)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, action=Once)
    parser.add_argument("--event", choices=EVENTS, action=Once)
    for key, choices in OPTIONS.items():
        parser.add_argument("--" + key, choices=choices, action=Once)
    args = parser.parse_args()
    try:
        config = read_config(args.root or Path.cwd())
    except (ValueError, OSError, RecursionError):
        parser.error("Cannot safely load .workflow/config.json. Check project path and preferences.")
    settings = {key: getattr(args, key) or config.get(key, choices[0]) for key, choices in OPTIONS.items()}
    if args.event:
        settings["level"], settings["action"] = classify(
            args.event, settings["autonomy"], settings["notifications"])
    print(json.dumps(settings))


if __name__ == "__main__":
    main()
