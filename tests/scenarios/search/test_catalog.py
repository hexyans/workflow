import unittest

from catalog import search


class SearchTest(unittest.TestCase):
    def test_empty_query(self):
        labels = ["Blue", "Green", "Blue"]
        self.assertEqual(search(labels, ""), labels)

    def test_partial_match(self):
        self.assertEqual(search(["新建", "打开"], "建"), ["新建"])
