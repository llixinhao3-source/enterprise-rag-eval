"""Compare unfiltered retrieval with scoped indexing on synthetic policies."""

from datetime import date
from pathlib import Path
import json
from rag import Index, select


def passages(rows, scope=None, day=None):
    for team, key, start, end, text in rows:
        if scope is not None:
            when = date.fromisoformat(day)
            if (
                team != scope
                or when < date.fromisoformat(start)
                or (end and when >= date.fromisoformat(end))
            ):
                continue
        yield dict(id=key, text=text, url="mock://" + team + "/" + key)


def run(data, model):
    indexes = {}

    def lookup(scope, day, q):
        key = (scope, day)
        if key not in indexes:
            docs = list(passages(data["docs"], scope, day))
            if not docs:
                return None
            index = Index(":memory:")
            index.build(docs, model)
            indexes[key] = index
        return select(indexes[key].search(q)["rerank"], model)

    try:
        results = []
        for team, day, q, gold in data["tests"]:
            results.append(
                dict(
                    team=team,
                    date=day,
                    question=q,
                    gold=gold,
                    baseline=lookup(None, None, q),
                    scoped=lookup(team, day, q),
                )
            )
        counts = {
            k: sum(r[k] == r["gold"] for r in results) for k in ("baseline", "scoped")
        }
        return dict(correct=counts, cases=results)
    finally:
        for index in indexes.values():
            index.db.close()


if __name__ == "__main__":
    data = json.loads(Path("business/policies.json").read_text())
    print(
        json.dumps(
            {model or "offline": run(data, model) for model in ("", "bge-zh")},
            ensure_ascii=False,
            indent=2,
        )
    )
