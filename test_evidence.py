import json
import unittest

from evidence_gate import ROOT, evaluate, search, verify


class Evidence(unittest.TestCase):
    def test_regression(self):
        rows = [
            evaluate(json.loads((ROOT / file).read_text()), "")
            for file in ("policies.json", "evidence-cases.json")
        ]
        self.assertEqual(
            rows,
            json.loads((ROOT.parent / "evidence-results.json").read_text())["offline"],
        )
        for row in rows:
            self.assertEqual(row["after"]["correct"], row["after"]["positive"])
            self.assertEqual(row["after"]["refused"], row["after"]["negative"])

    def ask(self, q, *sentences):
        hits = [
            {
                "id": str(i),
                "url": "mock://fixture",
                "text": s,
                "confidence": 0.95,
                "numbers_match": True,
            }
            for i, s in enumerate(sentences)
        ]
        return verify(q, hits, "")

    def test_conflict_before_numeric_filter(self):
        result = self.ask("培训费上限100元吗", "培训费上限100元。", "培训费上限200元。")
        self.assertEqual(result, {"id": None, "reason": "conflict"})

    def test_same_sentence(self):
        for text in (
            "培训申请提交给主管。餐费上限50元。",
            "培训费上限50元已作废。",
            "培训申请费用另行通知。",
        ):
            self.assertIsNone(self.ask("培训申请费用上限多少", text)["id"])

    def test_quote_not_entire_document(self):
        result = self.ask("培训费上限多少", "培训费上限300元。其他无关资料。")
        self.assertEqual(result["quote"], "培训费上限300元")

    def test_wrong_unit_and_number(self):
        for q in ("设备借用期限7小时吗", "设备借用最长17天吗"):
            self.assertIsNone(self.ask(q, "设备借用期限7天。")["id"])

    def test_no_implicit_global(self):
        with self.assertRaises(ValueError):
            search([], None, "2026-01-01", "培训费上限", "")
