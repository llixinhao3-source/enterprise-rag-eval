"""Evaluate retrieval only. Qrels never enter the candidate selector or scorer."""

import argparse, csv, hashlib, io, json, re, sqlite3, zipfile
from pathlib import Path


class CrossEncoder:
    def __init__(self, path):
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification

        torch.set_num_threads(4)
        self.tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            path, local_files_only=True, use_safetensors=True
        ).eval()
        if self.model.config.num_labels != 1:
            raise ValueError("expected single relevance logit")

    def __call__(self, query, passages):
        import torch

        inputs = self.tokenizer(
            [query] * len(passages),
            passages,
            padding=True,
            truncation=True,
            max_length=256,
            return_tensors="pt",
        )
        with torch.inference_mode():
            return self.model(**inputs).logits[:, 0].tolist()


def rerank(query, candidates, scorer):
    if not candidates:
        return []
    scores = scorer(query, [text for _, text in candidates])
    if len(scores) != len(candidates):
        raise ValueError("score count")
    return [pair[0] for pair, _ in sorted(zip(candidates, scores), key=lambda p: -p[1])]


def rank(ids, relevant):
    return next((n for n, key in enumerate(ids, 1) if key in relevant), 0)


def summary(rows):
    result = {}
    for method in ("bm25", "cross"):
        ranks = [rank(row[method], row["gold"]) for row in rows]
        result[method] = {
            "top1": ranks.count(1),
            "hit5": sum(bool(r) for r in ranks),
            "mrr5": round(sum(1 / r for r in ranks if r) / len(rows), 5),
        }
    for key, a, b in [("gains", "bm25", "cross"), ("losses", "cross", "bm25")]:
        result[key] = [
            r["qid"]
            for r in rows
            if rank(r[a], r["gold"]) != 1 and rank(r[b], r["gold"]) == 1
        ]
    return result


def evaluate(archive, model):
    with zipfile.ZipFile(archive) as z:

        def records(name):
            return [
                json.loads(line)
                for line in z.read("scifact/" + name + ".jsonl").splitlines()
            ]

        docs = records("corpus")
        queries = {str(q["_id"]): q["text"] for q in records("queries")}
        gold = {}
        for q, d, s in list(
            csv.reader(
                io.StringIO(z.read("scifact/qrels/test.tsv").decode()), delimiter="\t"
            )
        )[1:]:
            if int(s) > 0:
                gold.setdefault(q, []).append(d)
    if len(docs) != 5183 or len(gold) < 100:
        raise ValueError("unexpected split")
    db = sqlite3.connect(":memory:")
    db.execute(
        "create virtual table docs using fts5(id unindexed, body, tokenize='porter unicode61')"
    )
    db.executemany(
        "insert into docs values (?,?)",
        [(str(d["_id"]), d["title"] + " " + d["text"]) for d in docs],
    )
    scorer = CrossEncoder(model)
    rows = []
    for qid in sorted(gold, key=int)[:100]:
        q = queries[qid]
        terms = " OR ".join('"' + w + '"' for w in re.findall(r"\w+", q))
        hits = db.execute(
            "select id,body from docs where docs match ? order by bm25(docs),id limit 5",
            (terms,),
        ).fetchall()
        rows.append(
            dict(
                qid=qid,
                gold=gold[qid],
                bm25=[d for d, _ in hits],
                cross=rerank(q, hits, scorer),
            )
        )

    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    return dict(
        dataset="BEIR/SciFact test",
        archive_sha256=digest(archive),
        weights_sha256=digest(model / "model.safetensors"),
        documents=len(docs),
        summary=summary(rows),
        rows=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive", type=Path)
    p.add_argument("model", type=Path)
    args = p.parse_args()
    data = evaluate(args.archive, args.model)
    Path("benchmark-results.json").write_text(json.dumps(data, indent=1) + "\n")
    print(data["summary"])
