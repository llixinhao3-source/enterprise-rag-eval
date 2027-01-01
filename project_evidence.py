"""Validate extractive scripts against trusted source records, never generated citations."""

import hashlib, json, re
from pathlib import Path

DEFAULT = json.loads((Path(__file__).parent / "business/procedure.json").read_text())


def conflicts(refs, policy=DEFAULT):
    facts = []
    for ref in refs:
        for part in re.split("[｜。；！]", ref["quote"]):
            objects = [
                k
                for k, words in policy["objects"].items()
                if any(w in part for w in words)
            ]
            hits = [
                k
                for k, words in policy["actions"].items()
                if any(w in part for w in words)
            ]
            if (
                len(hits) != 1
                or len(objects) > 1
                or any(w in part for w in policy["uncertain"])
            ):
                continue
            pos = min(part.index(w) for w in policy["actions"][hits[0]] if w in part)
            negative = any(w in part[:pos] for w in policy["negative"])
            facts.append(
                (ref["id"], hits[0], objects[0] if objects else None, negative)
            )
    result = []
    for i, (a, act, obj, neg) in enumerate(facts):
        for b, other, target, inv in facts[:i]:
            if act == other and neg != inv and (not obj or not target or obj == target):
                result.append(
                    dict(action=act, sources=[b, a], implicit=not obj or not target)
                )
    return result


def audit(space, project, documents, refs, script, lines, policy=None):
    docs = {}
    for d in documents:
        if d["active"] and (d["space"], d["project"]) == (space, project):
            if d["id"] in docs:
                raise ValueError("ambiguous source")
            docs[d["id"]] = d
    selected = {}
    for r in refs:
        d = docs.get(r["id"])
        if (
            not d
            or r["id"] in selected
            or d["source"] != r["source"]
            or d["text"] != r["quote"]
            or hashlib.sha256(d["text"].encode()).hexdigest() != r["digest"]
        ):
            raise ValueError("unverified reference")
        selected[r["id"]] = r
    if not lines or len(script) != len(lines):
        raise ValueError("missing attribution")
    coverage = []
    for n, ((key, part), line) in enumerate(zip(script, lines), 1):
        ref = selected.get(key)
        chunks = ref["quote"].split("｜") if ref else []
        if (
            type(part) != int
            or not 0 <= part < len(chunks)
            or not line.strip()
            or chunks[part] != line
        ):
            raise ValueError("unsupported line")
        coverage.append(dict(line=n, id=key, part=part, digest=ref["digest"]))
    return dict(
        verified=len(coverage),
        total=len(lines),
        attribution=coverage,
        conflicts=conflicts(refs, policy) if policy else [],
    )
