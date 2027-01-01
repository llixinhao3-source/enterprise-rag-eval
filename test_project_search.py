import unittest
from project_search import search


class Projects(unittest.TestCase):
    def test_partition(self):
        row = dict(
            space="a",
            project="menu",
            active=True,
            id="1",
            source="menu-v1",
            text="午后咖啡",
        )
        docs = [
            row,
            dict(row, space="b"),
            dict(row, project="x"),
            dict(row, active=False),
        ]
        self.assertEqual(
            [r["source"] for r in search("a", "menu", "咖啡", docs)], ["menu-v1"]
        )
        self.assertFalse(search("a", "menu", "审批", docs))
        self.assertFalse(search("other", "menu", "咖啡", docs))
