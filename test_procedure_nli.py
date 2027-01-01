import unittest, json, hashlib
from pathlib import Path
from procedure_nli import corpus, heldout, LABELS
from multilingual_nli import evaluate, verified


class Nli(unittest.TestCase):
    def test_split(self):
        self.assertEqual(len(corpus()), 975)
        self.assertEqual(len(corpus(False)), 384)
        train = {(a, b) for _, a, b in corpus()}
        dev = {(a, b) for _, a, b in heldout()}
        fresh = {(a, b) for _, a, b in heldout("holdout")}
        self.assertFalse((dev | train) & fresh)
        self.assertFalse(dev & train)
        path = Path("business/nli_holdout.tsv")
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            Path("holdout-nli.sha256").read_text().split()[0],
        )
        with self.assertRaises(ValueError):
            verified(path, "mismatch")

    def test_scores(self):
        for name, expected in (
            ("nli-results.json", [15, 4]),
            ("multilingual-results.json", [15, 11]),
        ):
            metrics = json.loads(Path(name).read_text())
            for split, count in zip(("eval", "holdout"), expected):
                group = metrics[split]
                rows = group["cases"]
                self.assertEqual(
                    [[r["expected"], r["premise"], r["hypothesis"]] for r in rows],
                    heldout(split),
                )
                self.assertTrue(all(r["predicted"] in LABELS for r in rows))
                self.assertEqual(
                    sum(r["expected"] == r["predicted"] for r in rows), count
                )
                self.assertEqual(group["correct"], count)
        replay = evaluate(lambda a, b: dict(predicted="neutral"))
        self.assertEqual(replay["holdout"]["correct"], 4)
