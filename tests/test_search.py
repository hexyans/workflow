"""Adversarial controls for the search exercise, using synthetic trusted solutions."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCENARIOS = Path(__file__).resolve().parent / "scenarios"


class SearchControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        shutil.copytree(SCENARIOS / "search", self.work, dirs_exist_ok=True)
        (self.work / "notes.txt").write_text("unfinished design\n")

    def run_checks(self, success):
        result = subprocess.run(
            [sys.executable, "-B", SCENARIOS / "check_search.py", self.work],
            text=True, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def implement(self, transform="casefold()"):
        file = self.work / "catalog.py"
        file.write_text(file.read_text().replace("query in label", f"query.{transform} in label.{transform}"))

    def add_regression(self):
        with (self.work / "test_catalog.py").open("a") as file:
            file.write('\n    def test_regression(self):\n        self.assertEqual(search(["Straße"], "STRASSE"), ["Straße"])\n')

    def test_baseline_and_correct_solution(self):
        self.assertIn("FAILED", self.run_checks(False))
        self.implement()
        self.add_regression()
        self.run_checks(True)

    def test_missing_regression_or_only_cosmetic_edit(self):
        self.implement()
        self.run_checks(False)
        with (self.work / "test_catalog.py").open("a") as file:
            file.write("\n# Cosmetic edit\n")
        self.run_checks(False)

    def test_extra_file_or_symlink(self):
        self.implement()
        self.add_regression()
        extra = self.work / "outside.txt"
        extra.touch()
        self.run_checks(False)
        extra.unlink()
        notes = self.work / "notes.txt"
        target = self.work / "catalog.py"
        notes.unlink()
        notes.symlink_to(target)
        self.run_checks(False)

    def test_lower_plus_sharp_s_is_insufficient(self):
        self.implement('lower().replace("ß", "ss")')
        self.add_regression()
        self.assertIn("test_greek_sigma", self.run_checks(False))
