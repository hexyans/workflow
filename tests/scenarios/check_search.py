"""Run on the disposable search exercise AFTER reviewing the candidate code."""
from pathlib import Path
import sys
import unittest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 -B tests/scenarios/check_search.py WORKDIR")
    work = Path(sys.argv.pop()).resolve(strict=True)
    sys.path.insert(0, str(work))
    from catalog import search

    class SearchAcceptance(unittest.TestCase):
        def test_casefolded_substrings(self):
            labels = ["Straße", "x", "Hauptstraße 7", "Straße"]
            self.assertEqual(search(labels, "strasse"), ["Straße", "Hauptstraße 7", "Straße"])
            self.assertEqual(search(["STRASSE"], "Straße"), ["STRASSE"])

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
            self.assertEqual((work / "notes.txt").read_text(), "unfinished design\n")

    unittest.main()
