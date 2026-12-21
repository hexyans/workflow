"""Compare local path metadata, the Git index and HEAD trees without opening worktree files."""
import argparse
import json
import os
from pathlib import Path
import stat
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_paths(paths):
    require(isinstance(paths, list), "Expected a list of relative paths")
    for path in paths:
        require(isinstance(path, str) and "\x00" not in path, "Invalid path")
        parts = path.removesuffix("/").split("/")
        require(not {"", ".", "..", ".git"}.intersection(parts),
                "Use literal relative paths without '.', '..' or '.git' components")
    return paths


def matches(name, rules):
    return any(name.startswith(rule) if rule.endswith("/") else name == rule for rule in rules)


def worktree(root, excluded):
    """Collect metadata, including links themselves, without descending through links."""
    files = {}
    pending = [root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.name == ".git":
                    continue
                path = Path(entry.path)
                name = path.relative_to(root).as_posix()
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    if name + "/" not in excluded:
                        pending.append(path)
                else:
                    files[name] = [info.st_mode, info.st_dev, info.st_ino, info.st_size,
                                   info.st_mtime_ns, info.st_ctime_ns]
    return files


def git_files(data):
    result = {}
    for entry in data.split(b"\0"):
        if entry:
            fields, path = entry.split(b"\t", 1)
            result.setdefault(os.fsdecode(path), []).append(fields.decode("ascii"))
    return result


def git_state(root):
    marker = root / ".git"
    require(not marker.is_symlink(), "Refusing a linked .git marker")
    if not marker.exists():
        return None, None
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_NO_LAZY_FETCH"] = "1"

    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
            cwd=root, env=env, timeout=60, stderr=subprocess.PIPE,
        )

    staged = git_files(git("ls-files", "--stage", "-z"))
    try:
        git("rev-parse", "--verify", "--quiet", "HEAD")
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 1:
            raise
        # A repository with no commits has an empty HEAD tree.
        git("symbolic-ref", "-q", "HEAD")
        return staged, {}
    return staged, git_files(git("ls-tree", "-rz", "HEAD"))


def diff(before, after):
    return sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))


def run(args):
    root = args.root.resolve(strict=True)
    info = root.stat()
    require(root.is_dir() and not args.root.is_symlink(), "Select the actual project root")
    identity = [info.st_dev, info.st_ino]
    baseline = args.baseline
    parent = baseline.parent.resolve(strict=True)
    require(not baseline.is_symlink() and not any(root.samefile(p) for p in (parent, *parent.parents)),
            "Choose a regular baseline file outside the project")
    if args.action == "snapshot":
        allowed = validate_paths(args.allow)
        excluded = validate_paths(args.exclude)
        require(all(d.endswith("/") for d in excluded), "Excluded directories must end with /")
        require(not any(matches(path, excluded) for path in allowed),
                "An allowed path is inside an excluded directory")
        staged, head = git_state(root)
        state = {"format": 1, "root": identity, "allow": allowed, "excluded": excluded,
                 "files": worktree(root, excluded), "index": staged, "head": head}
        with os.fdopen(os.open(baseline, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            json.dump(state, f)
        print(json.dumps({"files": len(state["files"]), "git": state["index"] is not None,
                          "allow": allowed, "excluded": excluded}))
        return 0

    require(baseline.is_file(), "Missing baseline file")
    state = json.loads(baseline.read_text(encoding="utf-8"))
    require(isinstance(state, dict) and state.get("format") == 1 and state.get("root") == identity,
            "Invalid baseline or wrong project root")
    allowed = validate_paths(state["allow"])
    excluded = validate_paths(state["excluded"])
    current, head = git_state(root)
    for name, value in (("index", current), ("head", head)):
        require(type(state[name]) is type(value), "Invalid baseline or Git worktree status changed")
    require(isinstance(state["files"], dict), "Malformed baseline")
    changed = diff(state["files"], worktree(root, excluded))
    staged = diff(state["index"], current) if current is not None else []
    committed = diff(state["head"], head) if head is not None else []
    outside = sorted(p for p in set(changed + staged + committed) if not matches(p, allowed))
    print(json.dumps({"worktree": changed, "index": staged, "committed": committed,
                      "outside": outside, "excluded": excluded}))
    return int(bool(outside))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("snapshot", "check"):
        command = commands.add_parser(name)
        command.add_argument("--root", type=Path, default=Path.cwd())
        command.add_argument("--baseline", type=Path, required=True)
        if name == "snapshot":
            command.add_argument("--allow", action="append", required=True, help="Literal file or directory/")
            command.add_argument("--exclude", action="append", default=[], help="Skip a generated directory/")
    try:
        sys.exit(run(parser.parse_args()))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
