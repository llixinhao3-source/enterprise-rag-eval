"""Local mDeBERTa NLI comparison. Premise first, then the proposed claim."""

import hashlib, json, sys
from pathlib import Path
from procedure_nli import heldout

MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
REV = "8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c"
WEIGHTS = "27c39e884c14b03cf46cfc5485971b6db70ff330220d93dfe729c63fde43af0e"
TOKENIZER = "3aca3ce69a0a35aeb144a52c4f1d41c4246b8785f8f398315cc8fb6b24057810"
ORDER = ("entailment", "neutral", "contradiction")


def verified(path, digest):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("model file mismatch: " + path.name)
    return str(path)


def load(folder):
    from tokenizers import Tokenizer
    import onnxruntime as ort
    import numpy as np

    folder = Path(folder)
    tok = Tokenizer.from_file(verified(folder / "tokenizer.json", TOKENIZER))
    tok.no_truncation()
    tok.no_padding()
    weights = folder / "onnx/model_quantized.onnx"
    if not weights.exists():
        weights = folder / weights.name
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 3
    model = ort.InferenceSession(
        verified(weights, WEIGHTS), opt, providers=["CPUExecutionProvider"]
    )

    def predict(a, b):
        if not a.strip() or not b.strip():
            raise ValueError("empty pair")
        enc = tok.encode(a, b)
        if len(enc.ids) > 512:
            raise ValueError("pair too long")
        fields = dict(
            input_ids=enc.ids,
            attention_mask=enc.attention_mask,
            token_type_ids=enc.type_ids,
        )
        logits = model.run(
            None,
            {
                i.name: np.array([fields[i.name]], dtype=np.int64)
                for i in model.get_inputs()
            },
        )[0][0]
        exp = np.exp(logits - logits.max())
        return dict(
            predicted=ORDER[int(logits.argmax())],
            score=round(float(exp.max() / exp.sum()), 4),
        )

    return predict


def evaluate(predict):
    results = {}
    for group in ("eval", "holdout"):
        rows = [
            dict(expected=t, premise=a, hypothesis=b, **predict(a, b))
            for t, a, b in heldout(group)
        ]
        results[group] = dict(
            total=len(rows),
            correct=sum(x["expected"] == x["predicted"] for x in rows),
            cases=rows,
        )
    return results


if __name__ == "__main__":
    predict = load(sys.argv[1])
    print(
        json.dumps(
            evaluate(predict) if len(sys.argv) == 2 else predict(*sys.argv[2:]),
            ensure_ascii=False,
            indent=2,
        )
    )
