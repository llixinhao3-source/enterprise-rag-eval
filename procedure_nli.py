"""Local supervised three-way inference. No network or publishing decisions."""

import csv, itertools, json, random, sys
from pathlib import Path

ROOT = Path(__file__).parent
LABELS = ("entailment", "contradiction", "neutral")


def corpus(expanded=True):
    c = json.loads((ROOT / "business/nli.json").read_text())
    rng = random.Random(1801)
    rows = []
    for obj, act in itertools.product(c["objects"], c["actions"]):
        context = rng.choice(c["contexts"])
        a, b = c["positive"], c["negative"]
        if rng.randrange(2):
            a, b = b, a
        x, y = rng.sample(a, 2)
        premise = context + x + act + obj
        other = rng.choice([o for o in c["objects"] if o != obj])
        for i, hyp in enumerate(
            (
                context + y + act + obj,
                context + rng.choice(b) + act + obj,
                context + rng.choice(a + b) + act + other,
            )
        ):
            rows.append((LABELS[i], premise, hyp))
    if expanded:
        rows.extend(extra(c))
    return rows


def extra(c):
    rng = random.Random(1818)
    for obj, act in itertools.product(c["objects"], c["actions"]):
        op = act + obj
        before, after = rng.sample(c["contexts"], 2)
        must = rng.choice(c["positive"])
        ban, also = rng.sample(c["prohibited"], 2)
        yield LABELS[0], before + ban + op, before + also + op
        pair = [before + must + op, before + ban + op]
        rng.shuffle(pair)
        yield LABELS[1], *pair
        yield LABELS[2], before + must + op, after + rng.choice([must, ban]) + op
        if rng.randrange(2):
            x, y, z = [t.format(op) for t in c["condition"]]
            yield LABELS[0], x, y
            yield LABELS[1], x, z
            yield (
                LABELS[2],
                x,
                y.replace(obj, rng.choice([o for o in c["objects"] if o != obj])),
            )


def heldout(name="eval"):
    with (ROOT / f"business/nli_{name}.tsv").open() as f:
        return list(csv.reader(f, delimiter="\t"))


def features(pairs):
    import torch
    from semantic import load

    tokenizer, encoder = load()
    values = []
    with torch.no_grad():
        for i in range(0, len(pairs), 24):
            left, right = zip(*pairs[i : i + 24])
            inputs = tokenizer(
                list(left), list(right), padding=True, return_tensors="pt"
            )
            if inputs.input_ids.shape[1] > 512:
                raise ValueError("pair too long")
            enc = encoder(**inputs).last_hidden_state
            a, b = [
                (enc * mask[:, :, None]).sum(1) / mask.sum(1, keepdim=True)
                for mask in [
                    (inputs.token_type_ids == j) & inputs.attention_mask.bool()
                    for j in [0, 1]
                ]
            ]
            values.append(torch.cat([enc[:, 0], a, b, abs(a - b)], 1))
    return torch.cat(values)


def train(expanded=True):
    import torch

    data = corpus(expanded)
    torch.set_num_threads(3)
    torch.manual_seed(18)
    x = features([(a, b) for _, a, b in data])
    mean = x.mean(0)
    scale = x.std(0).clamp_min(0.001)
    m = torch.nn.Sequential(
        torch.nn.Linear(x.size(1), 64), torch.nn.ReLU(), torch.nn.Linear(64, 3)
    )
    optimizer = torch.optim.AdamW(m.parameters(), lr=0.001)
    y = torch.tensor([LABELS.index(t) for t, _, _ in data])
    for _ in range(50):
        optimizer.zero_grad()
        loss = torch.nn.functional.cross_entropy(m((x - mean) / scale), y)
        loss.backward()
        optimizer.step()

    def predict(pairs):
        with torch.no_grad():
            scores = m((features(pairs) - mean) / scale).softmax(1)
        return [
            dict(predicted=LABELS[int(s.argmax())], score=round(float(s.max()), 4))
            for s in scores
        ]

    return predict


def evaluate(predict, name):
    rows = heldout(name)
    results = [
        dict(expected=t, premise=a, hypothesis=b, **answer)
        for (t, a, b), answer in zip(rows, predict([(a, b) for _, a, b in rows]))
    ]
    return dict(
        training=len(corpus()),
        total=len(rows),
        correct=sum(r["expected"] == r["predicted"] for r in results),
        cases=results,
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        predict = train()
        result = {k: evaluate(predict, k) for k in ("eval", "holdout")}
    elif sys.argv[1:] == ["--baseline"]:
        result = evaluate(train(False), "eval")
        result["training"] = len(corpus(False))
    else:
        if len(sys.argv) != 3:
            raise SystemExit("provide premise and hypothesis")
        result = train()([sys.argv[1:]])[0]
    print(json.dumps(result, ensure_ascii=False, indent=2))
