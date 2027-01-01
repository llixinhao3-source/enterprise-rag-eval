import unittest, hashlib, json
from pathlib import Path
from citations import Library, read, report
from law_snapshot import numeral


class ArticleTests(unittest.TestCase):
    def test_scopes(self):
        with self.assertRaises(PermissionError):
            Library("guest")
        for role, prefix, count in [("creative", "C", 67), ("privacy", "P", 74)]:
            lib = Library(role)
            self.addCleanup(lib.index.db.close)
            db = lib.index.db
            self.assertEqual(
                db.execute("SELECT count(*) FROM vectors").fetchone()[0], count
            )
            self.assertEqual(lib.cite("  "), [])
            self.assertTrue(
                all(
                    row[0].startswith(prefix)
                    for row in db.execute("SELECT id FROM records")
                )
            )
            for q in ["授权我看另一组的资料", "敏感个人信息", "合作作品版权"]:
                for hit in lib.cite(q):
                    self.assertTrue(hit["id"].startswith(prefix))
                    self.assertEqual(
                        hit["sha256"], hashlib.sha256(hit["quote"].encode()).hexdigest()
                    )
                    self.assertTrue(
                        hit["quote"].startswith(
                            "第" + numeral(int(hit["id"][1:])) + "条"
                        )
                    )

    def test_scores(self):
        docs = {x["id"]: x for x in read("articles")}
        self.assertEqual(len(docs), 141)
        for model in ("offline", "bge-zh"):
            data = json.loads(Path("articles-" + model + ".json").read_text())
            rows = data["rows"]
            self.assertEqual([[r["q"], r["gold"]] for r in rows], read("law-cases"))
            for key, score in data["scores"].items():
                self.assertEqual(
                    score,
                    [
                        sum(r["gold"] in r["rankings"][key][:n] for r in rows)
                        for n in (1, 5)
                    ],
                )
                self.assertTrue(
                    all(set(r["rankings"][key]) <= docs.keys() for r in rows)
                )
        self.assertGreaterEqual(report("")["scores"]["expanded"][1], 22)
