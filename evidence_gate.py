"""Conservative, extractive answers over a trusted scope and configured fields."""

import argparse
import json
import re
from contextlib import closing
from datetime import date
from pathlib import Path

from rag import Index, select
from scoped import passages

ROOT = Path(__file__).parent / "business"
RULES = json.loads((ROOT / "evidence.json").read_text())


def topics(text):
    return {
        key
        for key, aliases in RULES["subjects"].items()
        if any(x in text for x in aliases)
    }


def verify(question, hits, model):
    def abstain(reason):
        return {"id": None, "reason": reason}

    subjects = topics(question)
    fields = [v for v in RULES["fields"].values() if re.search(v["ask"], question)]
    if (
        len(subjects) != 1
        or len(fields) != 1
        or re.search(RULES["unsupported"], question)
    ):
        return abstain("unsupported_or_compound")
    support = fields[0]["support"]
    eligible = []
    values = set()
    for hit in hits:
        for sentence in re.split("[。！？；\n]", hit["text"]):
            if topics(sentence) != subjects or re.search(
                "取消|作废|另行通知|不再|并非", sentence
            ):
                continue
            matches = re.findall(support, sentence)
            if matches:
                values.update(matches)
                eligible.append((hit, sentence))
    if not eligible:
        return abstain("missing_evidence")
    if len(values) > 1:
        return abstain("conflict")
    value = next(iter(values))
    units = set(re.findall(r"个工作日|天|小时|元", question))
    if not units.issubset(re.findall(r"个工作日|天|小时|元", value)):
        return abstain("unit_mismatch")
    if not set(re.findall(r"\d+", question)).issubset(re.findall(r"\d+", value)):
        return abstain("number_mismatch")
    if not select([h for h, _ in eligible], model):
        return abstain("low_confidence")
    hit, sentence = eligible[0]
    return {
        "id": hit["id"],
        "reason": "supported",
        "quote": sentence,
        "url": hit["url"],
    }


def search(rows, team, day, q, model):
    if not team or not day:
        raise ValueError("需要可信部门和生效日期")
    date.fromisoformat(day)
    docs = list(passages(rows, team, day))
    if not docs:
        return None, {"id": None, "reason": "empty_scope"}
    index = Index(":memory:")
    with closing(index.db):
        index.build(docs, model)
        hits = index.search(q)["rerank"]
        return select(hits, model), verify(q, hits, model)


def evaluate(data, model):
    rows = []
    for team, day, q, gold in data["tests"]:
        baseline, answer = search(data["docs"], team, day, q, model)
        rows.append(
            {
                "team": team,
                "day": day,
                "question": q,
                "gold": gold,
                "before": baseline,
                **answer,
            }
        )

    def metrics(key):
        positives = [r for r in rows if r["gold"]]
        negatives = [r for r in rows if not r["gold"]]
        return {
            "positive": len(positives),
            "correct": sum(r[key] == r["gold"] for r in positives),
            "negative": len(negatives),
            "refused": sum(r[key] is None for r in negatives),
        }

    return {"before": metrics("before"), "after": metrics("id"), "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bge", action="store_true")
    parser.add_argument("--ask", nargs=3, metavar=("TEAM", "DATE", "QUESTION"))
    args = parser.parse_args()
    tables = [
        json.loads((ROOT / f).read_text())
        for f in ("policies.json", "evidence-cases.json")
    ]
    if args.ask:
        result = search(
            [row for t in tables for row in t["docs"]],
            *args.ask,
            "bge-zh" if args.bge else "",
        )[1]
    else:
        result = {
            model or "offline": [evaluate(t, model) for t in tables]
            for model in (["", "bge-zh"] if args.bge else [""])
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))
