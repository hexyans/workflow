"""Store one compact snapshot per project and task. No agent actions are replayed."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import time


EVENTS = ("decision", "phase", "failure", "pause", "handoff", "complete")
TASK = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
HEAD = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
FIELDS = {"goal", "phase", "stop", "next"}
LISTS = {"acceptance", "decisions", "findings", "evidence", "blockers", "completed"}
LIMIT = 32768
# Defense in depth. The caller must sanitize every field before saving.
PRIVATE = re.compile(
    r"(?i)(/Users/|/home/|[A-Z]:\\Users\\|://[^ /]+@|bearer\s+|"
    r"(?:password|api[_-]?key|token|secret)\s*[:=]|-----BEGIN .*PRIVATE KEY)"
)


class Conflict(Exception):
    pass


class InvalidRecord(ValueError):
    pass


def require(ok):
    if not ok:
        raise ValueError("invalid input or unsafe state")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def parse(stream):
    data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT)
    return json.loads(data.decode(), object_pairs_hook=unique)


def validate_summary(summary, event):
    def text(value):
        return (isinstance(value, str) and value.isprintable() and value.strip()
                and len(value) <= 320 and not PRIVATE.search(value))

    require(isinstance(summary, dict) and FIELDS <= summary.keys() <= FIELDS | LISTS | {"no_progress"})
    for field in FIELDS:
        value = summary[field]
        require(text(value) or (field == "next" and value == "" and event == "complete"))
    for field in LISTS:
        values = summary.get(field, [])
        require(isinstance(values, list) and len(values) <= 32 and all(map(text, values)))
    count = summary.get("no_progress", 0)
    require(type(count) is int and count >= 0)


def project_root(path):
    root = path.resolve(strict=True)
    info = root.stat()
    require(stat.S_ISDIR(info.st_mode) and not path.is_symlink())
    if sys.platform == "darwin":
        # resolve() retains the input case. Darwin's F_GETPATH (50, MAXPATHLEN
        # bytes) returns the stored spelling, including parent directories.
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            data = fcntl.fcntl(fd, getattr(fcntl, "F_GETPATH", 50), bytes(1024))
            name, end, _ = data.partition(b"\0")
            root = Path(os.fsdecode(name))
            require(end and root.is_absolute() and os.path.samestat(info, root.stat()))
        finally:
            os.close(fd)
    return root, info


def git_head(root):
    # Inspect only the supplied project, not a parent repository or remote.
    marker = root / ".git"
    if not marker.exists() or marker.is_symlink():
        return None
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"
    try:
        head = subprocess.check_output(
            ["git", "--no-optional-locks", "--git-dir=.git", "rev-parse", "--verify", "HEAD"],
            cwd=root, env=env, stderr=subprocess.DEVNULL, timeout=5,
        ).strip().decode("ascii")
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return head if HEAD.fullmatch(head) else None


def private(fd):
    info = os.fstat(fd)
    require(info.st_uid == os.geteuid() and not info.st_mode & 0o077)
    return info


def read(directory, name, project, task):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as stream:
        info = private(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        # Only content errors can be isolated. Access and storage errors are fatal.
        try:
            return decode_record(stream, project, task)
        except (ValueError, RecursionError) as exc:
            raise InvalidRecord from exc


def decode_record(stream, project, task):
    record = parse(stream)
    require(isinstance(record, dict) and set(record) == {
        "schema", "project", "task", "revision", "event", "head", "saved_at", "summary",
    })
    require(type(record["schema"]) is int and record["schema"] == 1)
    require(record["project"] == project and TASK.fullmatch(task) and record["task"] == task)
    require(type(record["revision"]) is int and record["revision"] > 0)
    require(type(record["saved_at"]) is int and record["event"] in EVENTS)
    head = record["head"]
    require(head is None or (isinstance(head, str) and HEAD.fullmatch(head)))
    validate_summary(record["summary"], record["event"])
    return record


def write(directory, name, record):
    data = json.dumps(record, ensure_ascii=False).encode()
    require(len(data) <= LIMIT)
    tmp = ".checkpoint-" + secrets.token_hex(16)
    fd = os.open(tmp, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, name, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(tmp, dir_fd=directory)
        except FileNotFoundError:
            pass


def stale(record, head):
    if head is None and record["head"] is None:
        return None
    return record["head"] != head


def open_store(store, root_stat, create):
    """Walk from / without following links, checking real directories before mkdir."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    require(store.anchor == "/" and ".." not in store.parts)
    directory = os.open("/", flags)
    try:
        for part in store.parts[1:]:
            require(not os.path.samestat(root_stat, os.fstat(directory)))
            try:
                child = os.open(part, flags, dir_fd=directory)
            except FileNotFoundError:
                if not create:
                    return None
                try:
                    os.mkdir(part, 0o700, dir_fd=directory)
                except FileExistsError:
                    pass  # Another writer may have created the same directory.
                child = os.open(part, flags, dir_fd=directory)
            os.close(directory)
            directory = child
        require(not os.path.samestat(root_stat, os.fstat(directory)))
        result, directory = directory, None
        return result
    finally:
        if directory is not None:
            os.close(directory)


def run(args):
    root, info = project_root(args.root)
    identity = f"{info.st_dev}:{info.st_ino}:{root}"
    project = hashlib.sha256(os.fsencode(identity)).hexdigest()
    store = args.store.expanduser().absolute()
    # macOS exposes temporary directories through system aliases /var and /tmp.
    if sys.platform == "darwin" and store.parts[1:2] in (("var",), ("tmp",)):
        store = Path("/private") / store.relative_to("/")
    require(store.resolve() == store and not store.is_relative_to(root))
    if args.action != "list":
        require(TASK.fullmatch(args.task))
    if args.action == "save":
        summary = parse(sys.stdin.buffer)
        validate_summary(summary, args.event)
        require(args.revision >= 0)
    directory = open_store(store, info, args.action == "save")
    if directory is None:
        if args.action == "list":
            return {"tasks": []}
        raise Conflict("not_found")

    try:
        private(directory)
        head = git_head(root)
        if args.action == "list":
            tasks = []
            invalid = 0
            for name in sorted(os.listdir(directory)):
                if name.startswith(project + "-") and name.endswith(".json"):
                    task = name[len(project) + 1:-5]
                    try:
                        record = read(directory, name, project, task)
                    except InvalidRecord:
                        record = None
                    if record is None:
                        invalid += 1
                    elif record["event"] != "complete":
                        tasks.append({key: record[key] for key in ("task", "revision", "event", "saved_at")})
                        tasks[-1].update(phase=record["summary"]["phase"], stale=stale(record, head))
            if invalid:
                return {"tasks": tasks, "incomplete": True,
                        "warnings": [{"code": "invalid_record", "count": invalid}]}
            return {"tasks": tasks}

        name = f"{project}-{args.task}.json"
        if args.action == "save":
            # All cooperating writers re-read the revision while holding the same lock.
            fcntl.flock(directory, fcntl.LOCK_EX)
        record = read(directory, name, project, args.task)
        if args.action == "save":
            if args.revision != (record["revision"] if record else 0):
                raise Conflict("revision_mismatch")
            if record and record["event"] == "complete":
                raise Conflict("completed")
            if record and record["summary"].get("no_progress"):
                require("no_progress" in summary)
            record = {"schema": 1, "project": project, "task": args.task,
                      "revision": args.revision + 1, "event": args.event, "head": head,
                      "saved_at": int(time.time()), "summary": summary}
            write(directory, name, record)
        if not record:
            raise Conflict("not_found")
        return {**record, "stale": stale(record, head)}
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("save", "load", "list"):
        sub = commands.add_parser(action, allow_abbrev=False)
        sub.add_argument("--root", type=Path, required=True)
        sub.add_argument("--store", type=Path, default=Path("~/.local/state/workflow"))
        if action != "list":
            sub.add_argument("--task", required=True)
        if action == "save":
            sub.add_argument("--revision", type=int, required=True)
            sub.add_argument("--event", choices=EVENTS, required=True)
    try:
        result = run(parser.parse_args())
    except Conflict as exc:
        print(json.dumps({"error": str(exc)}))
        return 1
    except (ValueError, OSError, RecursionError, RuntimeError):
        print(json.dumps({"error": "invalid_input_or_storage"}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 3 if result.get("incomplete") else 0


if __name__ == "__main__":
    sys.exit(main())
