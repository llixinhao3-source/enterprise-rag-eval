"""Local adapter. Scope is supplied by the trusted project service."""

import hashlib, json, sys
from rag import Index


def search(space, project, query, documents, model=""):
    rows = [
        d
        for d in documents
        if d["space"] == space and d["project"] == project and d["active"]
    ]
    if not rows or not query.strip():
        return []
    index = Index(":memory:")
    try:
        index.build(
            [dict(id=d["id"], text=d["text"], url=d["source"]) for d in rows], model
        )
        matches = index.search(query)
        lexical = {row["id"] for row in matches["bm25"]}
        return [
            dict(
                id=r["id"],
                quote=r["text"],
                source=r["url"],
                digest=hashlib.sha256(r["text"].encode()).hexdigest(),
            )
            for r in matches["fusion"]
            if r["id"] in lexical
        ][:5]
    finally:
        index.db.close()


if __name__ == "__main__":
    print(json.dumps(search(**json.load(sys.stdin)), ensure_ascii=False))
