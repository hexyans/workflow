"""End-to-end checks for the standalone, read-only scope comparison tool."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "skills/workflow-implement/scripts/check_scope.py"


class ScopeTest(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name) / "project"
        self.root.mkdir()
        self.git_env = {"PATH": os.environ["PATH"], "HOME": str(self.root.parent),
                        "GIT_CONFIG_NOSYSTEM": "1"}
        self.baseline = self.root.parent / "scope.json"

    def tool(self, command, *options, status=0):
        result = subprocess.run(
            [sys.executable, "-B", TOOL, command, "--root", self.root, "--baseline",
             self.baseline, *options], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        if status != 2:
            return json.loads(result.stdout)

    def git(self, *args):
        subprocess.run(["git", "-C", self.root, *args], env=self.git_env,
                       check=True, capture_output=True)

    def test_allow_exact_or_subtree_and_detect_changed_dirty_file(self):
        self.git("init")
        dirty = self.root / "local.txt"
        dirty.write_text("original")
        self.git("add", "local.txt")
        dirty.write_text("dirty")
        self.tool("snapshot", "--allow", "src/", "--allow", "tests/a.py")
        self.tool("check")
        for path in ("src/sub/main", "tests/a.py"):
            new = self.root / path
            new.parent.mkdir(parents=True)
            new.write_text("ok")
        self.tool("check")
        dirty.write_text("other")
        (self.root / "src2").write_text("outside")
        (self.root / "tests/a.py.bak").write_text("outside")
        report = self.tool("check", status=1)
        self.assertEqual(report["outside"], ["local.txt", "src2", "tests/a.py.bak"])

    def test_non_git_deleted_renamed_and_excluded(self):
        for name in ("gone", "before"):
            (self.root / name).write_text("SENSITIVE_CONTENT")
        self.tool("snapshot", "--allow", "after", "--exclude", ".build/")
        self.assertNotIn("SENSITIVE_CONTENT", self.baseline.read_text())
        (self.root / ".build").mkdir()
        (self.root / ".build/cache").touch()
        self.assertEqual(self.tool("check")["excluded"], [".build/"])
        (self.root / "before").rename(self.root / "after")
        (self.root / "gone").unlink()
        self.assertEqual(self.tool("check", status=1)["outside"], ["before", "gone"])

    def test_index_only_change_and_unusual_filename(self):
        self.git("init")
        name = "file with whitespace\nand\ttab"
        (self.root / name).write_text("exists at snapshot")
        self.tool("snapshot", "--allow", "other")
        self.git("add", "--", name)
        result = self.tool("check", status=1)
        self.assertEqual(result["index"], [name])
        self.assertEqual(result["outside"], [name])

    def test_exclusion_does_not_hide_staging(self):
        self.git("init")
        self.tool("snapshot", "--allow", "src/", "--exclude", ".build/")
        (self.root / ".build").mkdir()
        (self.root / ".build/secret").touch()
        self.tool("check")
        self.git("add", ".build/secret")
        result = self.tool("check", status=1)
        self.assertEqual(result["outside"], [".build/secret"])

    def test_git_marker_change_blocks_verification(self):
        self.tool("snapshot", "--allow", "src/")
        self.git("init")
        self.tool("check", status=2)

    def test_committing_existing_staged_files_does_not_escape_check(self):
        self.git("init")
        file = self.root / "outside"
        for value in ("first", "second"):
            with self.subTest(value=value):
                file.write_text(value)
                self.git("add", "outside")
                self.baseline = self.root.parent / (value + ".json")
                self.tool("snapshot", "--allow", "allowed")
                self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.org",
                         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                         "commit", "-m", "Fixture")
                result = self.tool("check", status=1)
                self.assertEqual(result["index"], [])
                self.assertEqual(result["committed"], ["outside"])
                self.assertEqual(result["outside"], ["outside"])

    def test_directory_link_is_not_traversed(self):
        external = self.root.parent / "external"
        external.mkdir()
        (self.root / "link").symlink_to(external, target_is_directory=True)
        self.tool("snapshot", "--allow", "other")
        (external / "private.txt").write_text("private")
        self.tool("check")
        self.assertNotIn("private.txt", self.baseline.read_text())
        (self.root / "link").unlink()
        (self.root / "link").symlink_to(external / "private.txt")
        self.assertEqual(self.tool("check", status=1)["outside"], ["link"])

    def test_disallow_overwrite_corrupt_wrong_root_and_symlink_baseline(self):
        self.tool("snapshot", "--allow", "src/")
        original = self.baseline.read_bytes()
        self.tool("snapshot", "--allow", "different/", status=2)
        self.assertEqual(self.baseline.read_bytes(), original)
        link = self.root.parent / "link"
        link.symlink_to(self.baseline)
        self.baseline = link
        self.tool("check", status=2)
        self.baseline = link.resolve()
        self.root = self.root.parent / "other"
        self.root.mkdir()
        self.tool("check", status=2)
        self.baseline.write_text("{}")
        self.tool("check", status=2)

    def test_invalid_path_settings(self):
        for path in ("", ".", "./", "..", "/tmp", "src/../other", ".git/"):
            self.tool("snapshot", "--allow", path, status=2)
        alias = self.root.parent / "PROJECT"
        if not alias.exists():
            alias.symlink_to(self.root, target_is_directory=True)
        self.baseline = alias / "alias-baseline"
        self.tool("snapshot", "--allow", "other", status=2)
        self.assertFalse(self.baseline.exists())
        self.baseline = self.root / "inside"
        self.tool("snapshot", "--allow", "other", status=2)
        self.assertFalse(self.baseline.exists())
