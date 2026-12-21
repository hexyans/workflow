"""Exercise checkpoint persistence across processes with disposable projects."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/workflow-handoff/scripts/checkpoint.py"
SUMMARY = {
    "goal": "保留筛选顺序", "phase": "test", "stop": "仅本地", "next": "重跑回归",
    "acceptance": ["AC-01 结果保持原顺序"], "decisions": ["保留空格"],
    "findings": ["入口为列表页"], "evidence": ["AC-01 未验证"],
    "no_progress": 2, "blockers": ["缺少合成样本"], "completed": ["T-01"],
}


class Checkpoints(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.base = Path(home.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()
        self.git_env = {"PATH": os.environ["PATH"], "HOME": str(self.root.parent),
                        "GIT_CONFIG_NOSYSTEM": "1"}
        self.store = self.base / "state"

    def command(self, action, task="search", event="phase", revision=0):
        args = [sys.executable, "-B", SCRIPT, action, "--root", self.root, "--store", self.store]
        if action != "list":
            args += ["--task", task]
        if action == "save":
            args += ["--event", event, "--revision", str(revision)]
        return args

    def call(self, action, data=SUMMARY, status=0, **kwargs):
        result = subprocess.run(
            self.command(action, **kwargs), text=True, capture_output=True,
            input=data if isinstance(data, str) else json.dumps(data), timeout=10,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_read_only_no_creation(self):
        self.assertEqual(self.call("list")["tasks"], [])
        self.call("load", status=1)
        self.assertFalse(self.store.exists())

    def test_discover_resume_and_complete(self):
        self.call("save", event="failure")
        self.call("save", event="decision", task="other")
        state = self.call("load")
        self.assertIsNone(state["stale"])
        self.assertEqual(state["summary"], SUMMARY)
        self.assertEqual(state["revision"], 1)
        updated = dict(SUMMARY, next="验证边界", no_progress=0)
        self.call("save", data=updated, revision=1, event="handoff")
        self.assertEqual(self.call("load")["summary"], updated)
        self.call("save", revision=2, event="complete", data=dict(updated, next=""))
        self.assertEqual([s["task"] for s in self.call("list")["tasks"]], ["other"])
        self.assertEqual(self.call("load")["event"], "complete")
        self.call("save", revision=3, status=1)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_private_store_and_project_isolation(self):
        self.call("save")
        record, = self.store.glob("*.json")
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(str(self.root), record.read_text())
        self.root = self.base / "other"
        self.root.mkdir()
        self.assertEqual(self.call("list")["tasks"], [])
        self.call("load", status=1)
        self.call("save")
        self.assertEqual(len(list(self.store.glob("*.json"))), 2)
        self.store.chmod(0o755)
        self.call("list", status=2)

    def test_case_aliases_follow_directory_identity(self):
        actual = self.root / "Demo"
        actual.mkdir()
        alias = self.base / "PROJECT" / "demo"
        alias.mkdir(parents=True, exist_ok=True)
        self.root = alias
        saved = self.call("save")
        self.root = actual
        if not actual.samefile(alias):
            self.assertEqual(self.call("list"), {"tasks": []})
            self.call("load", status=1)
            self.assertNotEqual(self.call("save")["project"], saved["project"])
            return

        self.assertEqual([item["task"] for item in self.call("list")["tasks"]], ["search"])
        self.assertEqual(self.call("load"), saved)
        self.call("save", status=1)
        updated = self.call("save", revision=1, event="pause")
        self.root = alias
        self.assertEqual(self.call("load"), updated)
        self.assertEqual(self.call("list")["tasks"][0]["revision"], 2)
        self.assertEqual(len(list(self.store.glob("*.json"))), 1)

    def test_v1_record_remains_bound_to_original_path_and_directory(self):
        info = self.root.stat()
        identity = f"{info.st_dev}:{info.st_ino}:{self.root}"
        project = hashlib.sha256(os.fsencode(identity)).hexdigest()
        record = dict(schema=1, project=project, task="search", revision=1, event="phase",
                      head=None, saved_at=1, summary=SUMMARY)
        self.store.mkdir(mode=0o700)
        path = self.store / f"{project}-search.json"
        path.write_text(json.dumps(record))
        path.chmod(0o600)
        self.assertEqual(self.call("load"), dict(record, stale=None))
        self.call("save", revision=1)
        original = self.root
        self.root = original.rename(self.base / "moved")
        self.call("load", status=1)
        self.root = original
        self.root.mkdir()
        self.assertEqual(self.call("list"), {"tasks": []})
        self.call("load", status=1)
        self.assertNotEqual(self.call("save")["project"], project)

    def test_competing_writers_cannot_lose_update(self):
        self.call("save")
        def writer():
            process = subprocess.Popen(self.command("save", revision=1), stdin=subprocess.PIPE,
                                       stdout=subprocess.PIPE, text=True)
            process.stdin.write(json.dumps(SUMMARY))
            process.stdin.close()
            return process

        directory = os.open(self.store, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, directory)
        fcntl.flock(directory, fcntl.LOCK_EX)
        with writer() as first, writer() as second:
            try:
                for process in (first, second):
                    with self.assertRaises(subprocess.TimeoutExpired):
                        process.wait(timeout=0.3)
            finally:
                fcntl.flock(directory, fcntl.LOCK_UN)
            self.assertEqual(sorted(p.wait(timeout=10) for p in (first, second)), [0, 1])
            self.assertIn({"error": "revision_mismatch"}, [json.load(p.stdout) for p in (first, second)])
        self.assertEqual(self.call("load")["revision"], 2)

    def test_invalid_or_unbounded_data_not_persisted(self):
        for data in ('{"next":"a","next":"b"}', "{", [], {}, dict(SUMMARY, no_progress=True),
                     dict(SUMMARY, approval=True), dict(SUMMARY, next="access_token=abc"),
                     dict(SUMMARY, goal="raw\nlog"), dict(SUMMARY, evidence=["x" * 99999])):
            self.call("save", data=data, status=2)
        self.assertEqual(self.call("list")["tasks"], [])

    def test_no_progress_cannot_be_silently_dropped(self):
        self.call("save")
        summary = SUMMARY.copy()
        del summary["no_progress"]
        self.call("save", data=summary, revision=1, status=2)
        self.assertEqual(self.call("load")["summary"], SUMMARY)

    def test_corrupt_state_never_replaced(self):
        self.call("save")
        record, = self.store.glob("*.json")
        original = json.loads(record.read_text())
        for text in ("truncated", json.dumps(dict(original, revision=True)),
                     json.dumps(dict(original, task="swapped"))):
            record.write_text(text)
            self.assertEqual(self.call("list", status=3), {
                "tasks": [], "incomplete": True, "warnings": [{"code": "invalid_record", "count": 1}],
            })
            self.call("load", status=2)
            self.call("save", revision=1, status=2)
            self.assertEqual(record.read_text(), text)

    def test_list_preserves_valid_tasks_and_redacts_corruption(self):
        self.call("save", task="closed", event="complete")
        self.call("save", task="valid")
        expected = self.call("list")["tasks"]
        for task, data in (
            ("a", b'{"secret":"sensitive"'),
            ("b", b"\xff"),
            ("c", b"[" * 2000 + b"]" * 2000),
            ("z", None),
        ):
            saved = self.call("save", task=task)
            path = self.store / f'{saved["project"]}-{task}.json'
            if data is None:
                record = json.loads(path.read_text())
                record["summary"]["phase"] = "token=sensitive"
                data = json.dumps(record).encode()
            path.write_bytes(data)
        result = subprocess.run(self.command("list"), capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), {
            "tasks": expected, "incomplete": True, "warnings": [{"code": "invalid_record", "count": 4}],
        })

    def test_unsafe_files_abort_even_when_other_records_are_corrupt(self):
        self.call("save", task="a")
        bad, = self.store.glob("*.json")
        bad.write_text("truncated")
        self.call("save", task="b")
        unsafe, = self.store.glob("*-b.json")
        unsafe.chmod(0o644)
        self.assertEqual(self.call("list", status=2), {"error": "invalid_input_or_storage"})
        unsafe.chmod(0o600)
        (self.base / "hardlink").hardlink_to(unsafe)
        self.assertEqual(self.call("list", status=2), {"error": "invalid_input_or_storage"})

    def test_refuse_unsafe_paths(self):
        for task in ("../bad", ".", "", "foo/bar", "name\n"):
            self.call("save", task=task, status=2)
        (self.base / "link").symlink_to(self.root, target_is_directory=True)
        for store in (self.root, self.root / "state", self.base / "link",
                      self.base / "link" / "state"):
            self.store = store
            self.call("save", status=2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_private_directory_is_outside_project_even_through_aliases(self):
        alias = self.base / "PROJECT"
        if not alias.exists():
            alias.symlink_to(self.root, target_is_directory=True)
        self.store = alias / "deep" / "state"
        self.call("save", status=2)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_symlink_file_is_not_read_or_overwritten(self):
        self.call("save")
        record, = self.store.glob("*.json")
        target = self.base / "target"
        target.write_text("do not touch")
        record.unlink()
        record.symlink_to(target)
        for action in ("save", "load", "list"):
            self.call(action, status=2)
        self.assertEqual(target.read_text(), "do not touch")

    def test_head_change_invalidates_evidence(self):
        def git(*args):
            subprocess.run(["git", "-C", self.root, "-c", "user.name=Test",
                            "-c", "user.email=fixture@example.org", "-c", "commit.gpgsign=false",
                            "-c", "core.hooksPath=/dev/null", *args], env=self.git_env,
                           check=True, capture_output=True)
        git("init")
        git("commit", "--allow-empty", "-m", "first")
        self.call("save")
        self.assertFalse(self.call("load")["stale"])
        git("commit", "--allow-empty", "-m", "second")
        self.assertTrue(self.call("load")["stale"])
        self.assertTrue(self.call("list")["tasks"][0]["stale"])
