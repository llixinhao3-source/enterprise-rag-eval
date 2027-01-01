"""Article-level retrieval. Pass a trusted server role, never one from query text."""

from pathlib import Path
import hashlib, json, sys
from rag import Index

ROOT = Path(__file__).parent / "business"


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text())


class Library:
    def __init__(self, role, model=""):
        policy = read("access")
        groups = policy["groups"].get(role, [])
        if not groups:
            raise PermissionError("no collection")
        self.aliases = policy["aliases"]
        self.docs = [d for d in read("articles") if d["id"][0] in groups]
        self.index = Index(":memory:")
        self.index.build(self.docs, model)

    def search(self, q):
        if not q.strip():
            return []
        expanded = " ".join(
            [q] + [term for alias, term in self.aliases.items() if alias in q]
        )
        hits = self.index.search(expanded)
        return hits["fusion"][:5]

    def cite(self, q):
        return [
            dict(
                id=r["id"],
                source=r["url"],
                quote=r["text"],
                sha256=hashlib.sha256(r["text"].encode()).hexdigest(),
            )
            for r in self.search(q)
        ]


def report(model):
    lib = Library("compliance", model)
    try:
        rows = []
        for q, gold in read("law-cases"):
            raw = lib.index.search(q)
            results = dict(
                bm25=raw["bm25"],
                dense=raw["vector"],
                fusion=raw["fusion"],
                expanded=lib.search(q),
            )
            rows.append(
                dict(
                    q=q,
                    gold=gold,
                    rankings={k: [d["id"] for d in v[:5]] for k, v in results.items()},
                )
            )
        scores = {}
        for key in results:
            ids = [r["rankings"][key] for r in rows]
            scores[key] = [
                sum(r["gold"] in hits[:k] for hits, r in zip(ids, rows)) for k in (1, 5)
            ]
        return dict(model=model or "offline", scores=scores, rows=rows)
    finally:
        lib.index.db.close()


if __name__ == "__main__":
    model = "bge-zh" if "--bge" in sys.argv else ""
    if "--query" in sys.argv:
        lib = Library("compliance", model)
        print(
            json.dumps(
                lib.cite(sys.argv[sys.argv.index("--query") + 1]),
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        result = report(model)
        print(result["scores"])
        Path("articles-" + result["model"] + ".json").write_text(
            json.dumps(result, ensure_ascii=False, indent=1) + "\n"
        )
