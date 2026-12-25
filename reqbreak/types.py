"""What type of requirement a sentence is, from our own small trained model.

scripts/train_types.py learns the weights in types.json from the PROMISE NFR data set (Cleland-Huang and others,
2007, CC BY 4.0, https://doi.org/10.5281/zenodo.268542). This file only multiplies and adds, so it runs anywhere.
"""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

NAMES = {"function": "Function", "performance": "Performance", "usability": "Look and use", "security": "Security",
         "reliability": "Reliability", "operation": "Operation and upkeep", "legal": "Rules and law"}
SHARP = 3  # the raw scores are too timid. Chosen on half of the projects, see scripts/train_types.py
SURE = 0.6  # below this it says nothing, because a wrong label is worse than none
_WORD = re.compile(r"[a-z]+")
_SKIP = set("the a an of to and in on at by be is are for or as with this that it its from".split())
_MARKS = [("#number", re.compile(r"\d")), ("#percent", re.compile(r"\d\s*%|percent", re.I)),
          ("#time", re.compile(r"\b(?:seconds?|minutes?|hours?|days?|ms|milliseconds?)\b", re.I))]


def _stem(word):
    for end in ("ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) >= 4:
            return word[:-len(end)]
    return word


def features(text):
    """Words, pairs of words, and whether there is a number, a percentage or a time."""
    words = [_stem(w) for w in _WORD.findall(text.lower()) if w not in _SKIP]
    return {*words, *(f"{a} {b}" for a, b in zip(words, words[1:])), *(name for name, mark in _MARKS if mark.search(text))}


def spread(found, weights):
    """Rare features count more, and long sentences do not count more than short ones."""
    row = {f: weights[f] for f in found if f in weights}
    size = math.sqrt(sum(x * x for x in row.values())) or 1
    return {f: x / size for f, x in row.items()}


@lru_cache(maxsize=1)
def _model():
    path = Path(__file__).parent / "types.json"
    return json.loads(path.read_text(encoding="utf-8"))


def guess(text, model=None):
    """(type, how sure) for one sentence."""
    model = model or _model()
    scores = list(model["bias"])
    known = spread(features(text), model["rare"])
    if not known:
        return model["types"][0], 0.0
    for f, x in known.items():
        for n, w in enumerate(model["weights"][f]):
            scores[n] += x * w
    top = max(scores)
    parts = [math.exp(SHARP * (s - top)) for s in scores]
    best = max(range(len(parts)), key=parts.__getitem__)
    return model["types"][best], parts[best] / sum(parts)


@lru_cache(maxsize=20000)
def type_of(text):
    """The type, or None when the model is not sure."""
    kind, sure = guess(text)
    return kind if sure >= SURE else None
