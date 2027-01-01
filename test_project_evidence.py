import unittest, hashlib, csv
from pathlib import Path
from project_evidence import audit, conflicts, DEFAULT


class Evidence(unittest.TestCase):
    def test_pairs(self):
        with Path("business/claim_pairs.tsv").open() as f:
            for expected, a, b in csv.reader(f, delimiter="\t"):
                self.assertEqual(
                    bool(conflicts([dict(id=1, quote=a), dict(id=2, quote=b)])),
                    expected == "conflict",
                    (a, b),
                )
        self.assertFalse(
            conflicts(
                [dict(id=1, quote="器具需要清洗"), dict(id=2, quote="杯子不用清洗")]
            )
        )

    def test_authenticity(self):
        text = "先清洗器具｜再晾干"
        doc = dict(
            id="guide", space="s", project="p", active=True, source="book", text=text
        )
        ref = dict(
            id="guide",
            source="book",
            quote=text,
            digest=hashlib.sha256(text.encode()).hexdigest(),
        )

        def check(d=doc, r=ref, i=0, line="先清洗器具"):
            return audit("s", "p", [d], [r], [["guide", i]], [line], DEFAULT)

        self.assertEqual(check()["verified"], 1)
        for d in (
            dict(doc, active=False),
            dict(doc, space="b"),
            dict(doc, project="q"),
        ):
            with self.assertRaises(ValueError):
                check(d)
        for changes in (
            dict(r=dict(ref, digest="x")),
            dict(i=-1),
            dict(line="免洗器具"),
            dict(i=1),
        ):
            with self.assertRaises(ValueError):
                check(**changes)
