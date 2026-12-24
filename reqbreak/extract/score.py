"""Compare extraction results with human labels."""
import re
from collections import Counter
from decimal import Decimal

from reqbreak.schema import number_text

from .normalize import standard_unit

_LABEL = re.compile(r"^(==|<=|>=|<|>)\s*([-+]?[\d.,]+)\s*(\S.*)$")


def key(op, value, unit):
    return op, Decimal(number_text(value)).normalize(), standard_unit(unit)


def parse_label(line):
    match = _LABEL.match(line.strip())
    if not match:
        raise ValueError(f"write it like '<= 5 ms', not {line!r}")
    return key(*match.groups())


def merge_labels(first, checked):
    """A checker's answer replaces the first one."""
    return {int(p): lines for source in (first, checked) for p, lines in source.items()}


def item_keys(items):
    """Read units again from the original text, so runs made with older unit rules score fairly.

    Items today's checks would drop are left out.
    """
    for item in items:
        try:
            yield key(item["op"], item["value"], item.get("original_unit", item["unit"]))
        except ValueError:
            pass


def score(labels, results, positions):
    """labels: {position: [lines]}. results: rows from results.jsonl."""
    by_position = {r["position"]: r for r in results}
    right = found = wanted = used = 0
    seconds, mistakes = [], []
    for p in positions:
        if p not in labels or p not in by_position:
            continue
        used += 1
        expected = Counter(parse_label(line) for line in labels[p])
        actual = Counter(item_keys(by_position[p]["items"]))
        right += sum((expected & actual).values())
        found += sum(actual.values())
        wanted += sum(expected.values())
        seconds.append(by_position[p]["seconds"])
        if expected != actual:
            mistakes.append({"position": p, "missed": [str(k) for k in (expected - actual)],
                             "wrong": [str(k) for k in (actual - expected)]})
    return {"candidates": used, "asked": len(list(positions)), "correct": right, "suggested": found,
            "labelled": wanted,
            "precision": round(right / found, 3) if found else None,
            "recall_on_filtered_candidates": round(right / wanted, 3) if wanted else None,
            "average_seconds": round(sum(seconds) / len(seconds), 2) if seconds else None,
            "mistakes": mistakes}
