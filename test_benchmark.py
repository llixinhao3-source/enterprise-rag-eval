import json, unittest
from pathlib import Path
from benchmark import rerank, summary


class RetrievalTests(unittest.TestCase):
    def test_order(self):
        hits = [("a", "first"), ("b", "second")]
        self.assertEqual(rerank("q", hits, lambda q, d: [1, 1]), ["a", "b"])
        self.assertEqual(rerank("q", hits, lambda q, d: [0, 1]), ["b", "a"])
        with self.assertRaises(ValueError):
            rerank("q", hits, lambda q, d: [])

    def test_report(self):
        data = json.loads(Path("benchmark-results.json").read_text())
        rows = data["rows"]
        self.assertEqual(len(set(r["qid"] for r in rows)), 100)
        self.assertEqual(len(rows), 100)
        for r in rows:
            self.assertEqual(len(set(r["bm25"])), 5)
            self.assertCountEqual(r["bm25"], r["cross"])
        self.assertEqual(summary(rows), data["summary"])
