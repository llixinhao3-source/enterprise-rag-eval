"""Persistent hybrid retrieval over JSON passages."""
import argparse
import json
import re
import sqlite3
import time
import zlib
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen

import sqlite_vec


def terms(s):
    for word in re.findall(r"[a-z0-9]+|[一-鿿]+", s.lower()):
        if word.isascii() or len(word) == 1:
            yield word
        else:
            yield from (word[i:i+2] for i in range(len(word)-1))


def local(endpoint, **data):
    req = Request("http://127.0.0.1:11434/api/" + endpoint,
                  json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=90) as r:
        return json.load(r)


def embed(text, model, query=False):
    if model == "bge-zh":
        from semantic import encode
        return encode(text, query)
    if model:
        return local("embed", model=model, input=text)["embeddings"][0]
    v = [0.] * 2048
    units = list(terms(text)) + re.findall("[一-鿿]", text)
    for token in units:
        v[zlib.crc32(token.encode()) % len(v)] += 1
    if not units:
        raise ValueError("No Chinese or English terms")
    return v


class Index:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self.db.row_factory = sqlite3.Row

    def build(self, docs, model=""):
        ids = {d["id"] for d in docs}
        if not docs or len(ids) != len(docs):
            raise ValueError("Need unique passage IDs")
        vectors = [embed(d["text"], model) for d in docs]
        db = self.db
        with db:
            db.execute("BEGIN IMMEDIATE")
            for name in ("records", "words", "vectors", "config"):
                db.execute("DROP TABLE IF EXISTS " + name)
            db.execute("CREATE TABLE config(model TEXT)")
            db.execute("INSERT INTO config VALUES (?)", (model,))
            db.execute("CREATE TABLE records(id TEXT UNIQUE, text TEXT, url TEXT)")
            db.execute("CREATE VIRTUAL TABLE words USING fts5(tokens)")
            db.execute(f"CREATE VIRTUAL TABLE vectors USING vec0(v float[{len(vectors[0])}] distance_metric=cosine)")
            for i, (doc, vec) in enumerate(zip(docs, vectors), 1):
                db.execute("INSERT INTO records VALUES (?,?,?)",
                           (doc["id"], doc["text"], doc["url"]))
                db.execute("INSERT INTO words(rowid,tokens) VALUES (?,?)",
                           (i, " ".join(terms(doc["text"]))))
                db.execute("INSERT INTO vectors(rowid,v) VALUES (?,?)",
                           (i, sqlite_vec.serialize_float32(vec)))

    def search(self, query):
        tokens = set(terms(query))
        if not tokens:
            return {key: [] for key in ("bm25", "vector", "fusion", "rerank")}
        db = self.db
        model = db.execute("SELECT model FROM config").fetchone()[0]
        vec = sqlite_vec.serialize_float32(embed(query, model, query=True))
        lexical = [r[0] for r in db.execute(
            "SELECT rowid FROM words WHERE words MATCH ? ORDER BY rank,rowid LIMIT 20",
            (" OR ".join(sorted(tokens)),))]
        dense = list(db.execute(
            "SELECT rowid,distance FROM vectors WHERE v MATCH ? AND k=20 ORDER BY distance", (vec,)))
        sims = {r[0]: 1-r[1] for r in dense}
        vector = list(sims)
        scores = Counter()
        for channel in (lexical, vector):
            for rank, key in enumerate(channel, 1):
                scores[key] += 1/(60+rank)
        records = {k: dict(db.execute("SELECT * FROM records WHERE rowid=?", (k,)).fetchone())
                   for k in scores}

        def relevance(k):
            text = records[k]["text"].lower()
            coverage = len(tokens.intersection(terms(text))) / len(tokens)
            return .55*coverage + .3*sims.get(k, 0) + .15*(query.lower() in text)

        fused = sorted(scores, key=scores.get, reverse=True)
        ranked = sorted(fused, key=relevance, reverse=True)
        return {mode: [dict(records[k], numbers_match=set(re.findall(r"[0-9]+",query)).issubset(re.findall(r"[0-9]+",records[k]["text"])), confidence=round(relevance(k), 5)) for k in keys]
                for mode, keys in dict(bm25=lexical, vector=vector, fusion=fused, rerank=ranked).items()}


def select(hits, model):
    policies = json.loads(Path(__file__).with_name("business").joinpath("acceptance.json").read_text())
    policy = policies.get(model, policies["default"])
    if not hits or hits[0]["confidence"] < policy["min_score"]:
        return None
    if len(hits)>1 and hits[0]["confidence"]-hits[1]["confidence"] < policy["min_gap"]:
        return None
    if policy["match_numbers"] and not hits[0]["numbers_match"]:
        return None
    return hits[0]["id"]


def evaluate(index, cases):
    runs, latency = [], []
    for q, gold in cases:
        start = time.perf_counter()
        results = index.search(q)
        latency.append((time.perf_counter()-start)*1000)
        runs.append((q, gold, results))
    metrics = {}
    for mode in ("bm25", "vector", "fusion", "rerank"):
        ranks = []
        for _, gold, results in runs:
            if gold is not None:
                ranks.append(next((i for i,d in enumerate(results[mode],1) if d["id"] == gold), 0))
        metrics[mode] = dict(hit1=ranks.count(1)/len(ranks),
                             recall3=sum(0<r<=3 for r in ranks)/len(ranks),
                             mrr=sum(1/r if r else 0 for r in ranks)/len(ranks))
    details = []
    for q, gold, results in runs:
        top = results["rerank"]
        chosen = select(top, index.db.execute("SELECT model FROM config").fetchone()[0])
        details.append(dict(query=q, gold=gold, selected=chosen, correct=chosen==gold))
    negatives = [x for x in details if x["gold"] is None]
    return dict(metrics=metrics, cases=details,
                rejected=sum(x["correct"] for x in negatives), negatives=len(negatives),
                mean_ms=sum(latency)/len(latency))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["build","eval","ask"])
    p.add_argument("value", nargs="?")
    p.add_argument("--db", default="index.db")
    p.add_argument("--embed", default="")
    p.add_argument("--generate")
    args = p.parse_args()
    index = Index(args.db)
    if args.action == "build":
        index.build(json.loads(Path(args.value or "docs.json").read_text()), args.embed)
    elif args.action == "eval":
        print(json.dumps(evaluate(index, json.loads(Path(args.value or "cases.json").read_text())),
                         ensure_ascii=False, indent=2))
    else:
        if not args.value:
            p.error("Provide a question")
        hits = index.search(args.value)["rerank"]
        if select(hits,index.db.execute("SELECT model FROM config").fetchone()[0]) is None:
            print("证据不足")
        else:
            doc = hits[0]
            print(doc["text"], doc["url"])
            if args.generate:
                print(local("generate", model=args.generate, stream=False,
                            prompt=f"仅按证据回答，不足则拒答。证据 {doc['text']} 问题 {args.value}")["response"])
