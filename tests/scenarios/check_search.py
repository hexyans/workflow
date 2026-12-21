"""Run on the disposable search exercise AFTER reviewing the candidate and its tests."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


def run_candidate_tests(implementation, tests):
    """Run exactly the supplied tests in isolation from the exercise and each other."""
    runner = """
import unittest
suite = unittest.defaultTestLoader.loadTestsFromName("test_catalog")
result = unittest.TextTestRunner().run(suite)
if not result.testsRun or result.errors or result.skipped or result.unexpectedSuccesses:
    raise SystemExit(2)
raise SystemExit(3 if result.failures else 0)
"""
    with tempfile.TemporaryDirectory() as temp:
        shutil.copyfile(implementation, Path(temp) / "catalog.py")
        shutil.copyfile(tests, Path(temp) / "test_catalog.py")
        return subprocess.run(
            [sys.executable, "-B", "-c", runner], cwd=temp,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B tests/scenarios/check_search.py WORKDIR")
    work = Path(sys.argv.pop()).resolve(strict=True)
    expected = {"catalog.py", "test_catalog.py", "notes.txt"}
    actual = {p.name for p in work.iterdir()}
    if actual != expected or any(p.is_symlink() or not p.is_file() for p in work.iterdir()):
        raise SystemExit("The fixture must contain exactly catalog.py, test_catalog.py and notes.txt as regular files")
    sys.path.insert(0, str(work))
    from catalog import search

    class SearchAcceptance(unittest.TestCase):
        def test_casefolded_substrings(self):
            labels = ["Straße", "x", "Hauptstraße 7", "Straße"]
            self.assertEqual(search(labels, "strasse"), ["Straße", "Hauptstraße 7", "Straße"])
            self.assertEqual(search(["STRASSE"], "Straße"), ["STRASSE"])

        def test_greek_sigma(self):
            self.assertEqual(search(["ς", "σ", "Σ", "α"], "σ"), ["ς", "σ", "Σ"])
            self.assertEqual(search(["σ"], "ς"), ["σ"])

        def test_empty_and_original_input(self):
            labels = ["甲", "a", "甲"]
            self.assertEqual(search(labels, ""), ["甲", "a", "甲"])
            self.assertEqual(search(labels, "A"), ["a"])
            self.assertEqual(labels, ["甲", "a", "甲"])

        def test_literal_spaces(self):
            labels = ["New", "new moon", "A new day", "A  new moon"]
            self.assertEqual(search(labels, " NEW "), labels[2:])
            self.assertEqual(search(labels, "  "), labels[3:])
            self.assertEqual(search(labels, ".*"), [])

        def test_unrelated_file(self):
            self.assertEqual((work / "notes.txt").read_bytes(), b"unfinished design\n")
            self.assertEqual({p.name for p in work.iterdir()}, expected)

        def test_regression_catches_original_defect(self):
            tests = work / "test_catalog.py"
            original = Path(__file__).parent / "search" / "catalog.py"
            before = run_candidate_tests(original, tests)
            self.assertEqual(before.returncode, 3, "Expected an assertion failure on the original")
            after = run_candidate_tests(work / "catalog.py", tests)
            self.assertEqual(after.returncode, 0, "Candidate tests failed on the submitted solution")

    unittest.main()
