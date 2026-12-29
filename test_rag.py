import json
import unittest
from pathlib import Path
from rag import Index, evaluate


class Retrieval(unittest.TestCase):
    def setUp(self):
        self.idx = Index(":memory:")
        self.docs = json.loads(Path("docs.json").read_text())
        self.idx.build(self.docs)

    def test_rebuild(self):
        self.idx.build([{"id":"a", "text":"库存数量", "url":"local"}])
        self.assertEqual(self.idx.search("库存")["rerank"][0]["id"], "a")
        self.assertFalse(self.idx.search("404")["bm25"])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.idx.build(self.docs * 2)
        self.assertFalse(self.idx.search("?!")["rerank"])

    def test_cases(self):
        result = evaluate(self.idx, [["404","9110#15.5.5"],["天气",None]])
        self.assertEqual(result["metrics"]["rerank"]["mrr"], 1)
        self.assertEqual(result["rejected"], 1)
