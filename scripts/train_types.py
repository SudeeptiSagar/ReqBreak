"""Train and test the requirement type model.

    python scripts/train_types.py path/to/nfr.arff          tests it, then writes reqbreak/types.json
    python scripts/train_types.py path/to/nfr.arff --model qwen3:8b    also asks a large model the same questions

Get nfr.arff from https://doi.org/10.5281/zenodo.268542 (CC BY 4.0). Every test leaves out one whole project,
so the model is always judged on a project it has never seen.
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from reqbreak import types  # noqa: E402

GROUPS = {"F": "function", "PE": "performance", "SC": "performance", "US": "usability", "LF": "usability", "SE": "security",
          "A": "reliability", "FT": "reliability", "O": "operation", "MN": "operation", "PO": "operation", "L": "legal"}
ORDER = list(types.NAMES)


def read(path):
    rows = []
    for line in Path(path).read_text(encoding="latin-1").splitlines():
        m = re.match(r"\s*(\d+),'(.*)',\s*(\w+)\s*$", line)
        if m:
            rows.append((int(m[1]), " ".join(m[2].replace("\\'", "'").split()), GROUPS[m[3]]))
    return rows


def train(rows, least=2, strength=2e-3, steps=500):
    """Softmax regression. Small types get more weight, so they are not ignored."""
    found = [types.features(t) for _, t, _ in rows]
    seen = Counter(f for row in found for f in row)
    rare = {f: math.log((1 + len(rows)) / (1 + n)) + 1 for f, n in seen.items() if n >= least}
    names, X = sorted(rare), np.zeros((len(rows), len(rare)))
    place = {f: n for n, f in enumerate(names)}
    for n, row in enumerate(found):
        for f, x in types.spread(row, rare).items():
            X[n, place[f]] = x
    y = np.array([ORDER.index(k) for *_, k in rows])
    count = np.bincount(y, minlength=len(ORDER))
    weight = np.sqrt(len(y) / np.maximum(count, 1))[y]
    weight /= weight.sum()
    W, b, target = np.zeros((X.shape[1], len(ORDER))), np.zeros(len(ORDER)), np.eye(len(ORDER))[y]
    state = [np.zeros_like(W), np.zeros_like(W), np.zeros_like(b), np.zeros_like(b)]
    for step in range(1, steps + 1):  # Adam
        z = X @ W + b
        p = np.exp(z - z.max(1, keepdims=True))
        gap = (p / p.sum(1, keepdims=True) - target) * weight[:, None]
        for n, (value, slope) in enumerate(((W, X.T @ gap + strength * W), (b, gap.sum(0)))):
            state[2 * n] = .9 * state[2 * n] + .1 * slope
            state[2 * n + 1] = .999 * state[2 * n + 1] + .001 * slope**2
            value -= .1 * state[2 * n] / (1 - .9**step) / (np.sqrt(state[2 * n + 1] / (1 - .999**step)) + 1e-8)
    return {"types": ORDER, "bias": b.round(3).tolist(), "rare": {f: round(rare[f], 3) for f in names},
            "weights": {f: W[place[f]].round(3).tolist() for f in names}}


def report(name, want, got):
    """Accuracy, and F1 averaged over the types so that small types count as much as big ones."""
    print(f"\n{name}: {sum(a == b for a, b in zip(want, got))} of {len(want)} right ({np.mean([a == b for a, b in zip(want, got)]):.0%})")
    scores = []
    for k in ORDER:
        hit = sum(a == b == k for a, b in zip(want, got))
        precision, recall = hit / max(1, got.count(k)), hit / max(1, want.count(k))
        scores.append(2 * precision * recall / max(1e-9, precision + recall))
        print(f"  {k:12} {want.count(k):4} sentences, precision {precision:.0%}, recall {recall:.0%}")
    print(f"  average F1 {np.mean(scores):.2f}")


def ask(rows, model):
    from reqbreak.extract.model import _chat
    schema = {"type": "object", "properties": {"items": {"type": "array", "minItems": 1, "maxItems": 1,
                                                         "items": {"type": "string", "enum": ORDER}}}, "required": ["items"]}
    system = ("Say what type of requirement this is. function: something the system does. performance: speed, capacity or growth. "
              "usability: look, feel and ease of use. security: access and protection. reliability: uptime and coping with faults. "
              "operation: where and how it runs, other systems it works with, and upkeep. legal: laws, standards and policies.")
    return [_chat(model, system, t, schema, 1024, 60)[0] for _, t, _ in rows]


if __name__ == "__main__":
    data = read(sys.argv[1])
    truth, projects = [k for *_, k in data], sorted({p for p, *_ in data})
    print(len(data), "sentences,", len(projects), "projects")
    guesses = {}
    for p in projects:
        model = train([r for r in data if r[0] != p])
        for n, (q, text, _) in enumerate(data):
            if q == p:
                guesses[n] = types.guess(text, model)
    mine = [guesses[n] for n in range(len(data))]
    report("Our model", truth, [k for k, _ in mine])
    sure = [(a, k) for a, (k, s) in zip(truth, mine) if s >= types.SURE]
    print(f"  when it is sure: {sum(a == b for a, b in sure)} of {len(sure)} right ({np.mean([a == b for a, b in sure]):.0%}), silent on {len(data) - len(sure)}")
    report("Always the most common type", truth, ["function"] * len(truth))
    if "--model" in sys.argv:
        name = sys.argv[sys.argv.index("--model") + 1]
        report(name, truth, ask(data, name))
    (ROOT / "reqbreak/types.json").write_text(json.dumps(train(data), separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
