"""Put requirements into at most 18 groups, so a long document stays readable.

The document's own sections are used when it has them. Otherwise requirements with similar
wording go together, and the local model (or the most telling words) names each group.
"""
import re
from collections import Counter, defaultdict

import numpy as np

MOST = 18
_WORD = re.compile(r"[a-z][a-z-]{2,}")
_STOP = set("""the and for that this with shall must should will may can are was were been being have has had not any all its
from into onto over under than then when where which who whom whose what how each every other such only also more most
less least system systems software requirement requirements user users able provide provided provides support supported
use used using based following include includes including following between within during after before upon per via
they them their there these those our your one two three new same given case it's does make made well section page
document version specification date table figure""".split())


def by_section(rows, headings=None):
    """Group names per row, or None if the sections do not help.

    rows: (section number or None, title) per statement. headings: titles of sections, parents included.
    """
    if not rows or sum(1 for number, _ in rows if number) < 0.6 * len(rows):
        return None
    titles = {**{number: title for number, title in rows if number}, **(headings or {})}
    best, share = None, 0.5  # one group with over half of everything helps nobody
    for depth in (1, 2, 3):
        keys = [".".join(number.split(".")[:depth]) if number else None for number, _ in rows]
        counts = Counter(k or "Other" for k in keys)
        if len(counts) > MOST or (depth > 1 and len(rows) < 5 * len(counts)):
            break
        biggest = max(counts.values()) / len(rows)
        if len(counts) >= 3 and biggest < share:
            best, share = keys, biggest
    if best is None:
        return None
    return [f"{k} {titles[k]}" if k in titles else (f"Section {k}" if k else "Other") for k in best]


def _stem(word):
    return word[:-1] if word.endswith("s") and not word.endswith("ss") else word


def _plain_title(examples, telling):
    """A title without a model: a two-word phrase the group repeats, or its most telling words."""
    pairs = Counter()
    for text in examples:
        words = text.lower().split()
        pairs.update({f"{a} {b}" for a, b in zip(words, words[1:]) if _WORD.fullmatch(a) and _WORD.fullmatch(b)
                      and a not in _STOP and b not in _STOP and (_stem(a) in telling or _stem(b) in telling)})
    phrase, count = pairs.most_common(1)[0] if pairs else ("", 0)
    return phrase if count >= 3 else ", ".join(telling[:2])


def _vectors(texts):
    """TF-IDF vectors. Plain word counts, so they need no model."""
    tokens = [[_stem(w) for w in _WORD.findall(t.lower()) if w not in _STOP] for t in texts]
    seen = Counter(w for t in tokens for w in set(t))
    words = [w for w, n in seen.most_common(3000) if n > 1 and n < 0.4 * len(texts)] or list(seen)[:1] or ["x"]
    place = {w: i for i, w in enumerate(words)}
    matrix = np.zeros((len(texts), len(words)), dtype=np.float32)
    for row, t in enumerate(tokens):
        for w, n in Counter(t).items():
            if w in place:
                matrix[row, place[w]] = (1 + np.log(n)) * np.log(len(texts) / seen[w])
    return matrix, words


def _unit(matrix):
    return matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1e-9)


def _cluster(matrix, k, rounds=25):
    """K-means on directions, with a fixed start so the same file always gives the same groups."""
    rng = np.random.default_rng(7)
    centres = matrix[[rng.integers(len(matrix))]]
    while len(centres) < k:  # start from rows far from the centres so far
        far = 1 - (matrix @ centres.T).max(axis=1).clip(0, 1)
        centres = np.vstack([centres, matrix[rng.choice(len(matrix), p=far / far.sum())] if far.sum() > 0 else matrix[0]])
    label = None
    for _ in range(rounds):
        new = (matrix @ centres.T).argmax(axis=1)
        if label is not None and (new == label).all():
            break
        label = new
        centres = _unit(np.vstack([matrix[label == c].mean(axis=0) if (label == c).any() else centres[c]
                                   for c in range(k)]))
    return label, matrix @ centres.T


def by_meaning(texts, embed=None, name=None):
    """Group names per text. embed(texts) -> vectors or None. name(examples, words) -> str or None."""
    if len(texts) < 8:
        return ["All requirements"] * len(texts)
    counts, words = _vectors(texts)
    vectors = embed(texts) if embed else None
    matrix = _unit(np.asarray(vectors, dtype=np.float32) if vectors is not None else counts)
    k = int(min(MOST - 2, max(3, round((len(texts) / 4) ** 0.5))))
    label, closeness = _cluster(matrix, k)
    overall = counts.mean(axis=0)
    names, used = {}, set()
    for c in sorted(set(label), key=lambda c: -(label == c).sum()):
        rows = np.flatnonzero(label == c)
        telling = [words[i] for i in (counts[rows].mean(axis=0) - overall).argsort()[::-1][:6]]
        examples = [texts[i] for i in rows[closeness[rows, c].argsort()[::-1][:8]]]
        title = (name(examples, telling, sorted(used)) if name else None) or _plain_title([texts[i] for i in rows], telling)
        title = title[:1].upper() + title[1:]
        if title.lower() in used:
            title = f"{title} ({next((w for w in telling if w not in title.lower()), len(used))})"
        used.add(title.lower())
        names[c] = title
    return [names[c] for c in label]
