"""Compare two versions of a document: what was added, removed or changed, and what that breaks."""
import re
from collections import defaultdict

from .analysis import _key_words, evaluate_views
from .engine.units import family, get_unit, number
from .schema import WhatIf


def _same(statement):
    """The wording without the document's own number, because numbers often shift between versions."""
    text = statement.text
    if statement.ref and text.lstrip("[( \u2022\u00b7-").startswith(statement.ref):
        text = text.split(statement.ref, 1)[1]
    return " ".join(re.sub(r"^[\W_]+", "", text.lower()).split())


def match(old, new):
    """Pairs (old, new) of statements. Same text first, then the same number, then similar words."""
    pairs, left_old, left_new = [], [], []
    by_text = defaultdict(list)
    for s in new:
        by_text[_same(s)].append(s)
    for s in old:
        same = by_text.get(_same(s))
        pairs.append((s, same.pop(0))) if same else left_old.append(s)
    left_new = [s for rows in by_text.values() for s in rows]

    words_new = {s.id: _key_words(s.text) for s in left_new}
    words_old = {s.id: _key_words(s.text) for s in left_old}
    holders = defaultdict(list)
    for s in left_new:
        for w in words_new[s.id]:
            holders[w].append(s)
    scored = []
    for s in left_old:
        shared = defaultdict(int)
        for w in words_old[s.id]:
            for other in holders[w] if len(holders[w]) <= 200 else ():
                shared[other.id] += 1
        found = {o.id: o for w in words_old[s.id] for o in (holders[w] if len(holders[w]) <= 200 else ())}
        for other_id in shared:
            other = found[other_id]
            likeness = len(words_old[s.id] & words_new[other_id]) / len(words_old[s.id] | words_new[other_id])
            named = bool(s.ref) and s.ref == other.ref
            if likeness >= 0.6 or (named and likeness >= 0.3):
                scored.append((likeness + (0.5 if named else 0), s, other))
    used_old, used_new = set(), set()
    for _, a, b in sorted(scored, key=lambda x: -x[0]):
        if a.id not in used_old and b.id not in used_new:
            used_old.add(a.id)
            used_new.add(b.id)
            pairs.append((a, b))
    return (pairs, [s for s in left_old if s.id not in used_old], [s for s in left_new if s.id not in used_new])


def _size(item):
    try:
        return get_unit(item.unit).to_base(number(item.value))
    except ValueError:
        return item.value


def _value_changes(old_items, new_items):
    """Numbers that differ between two matched sentences, paired in reading order by kind of unit."""
    changes, rest = [], list(new_items)
    for a in old_items:
        b = next((x for x in rest if family(x.unit) == family(a.unit)), None)
        if b is None:
            continue
        rest.remove(b)
        if a.op != b.op or _size(a) != _size(b):
            changes.append((a, b))
    return changes


def compare(project, new_statements, new_items, doc=None):
    """How a new version differs from the project's document `doc`, and which budgets it would break."""
    old = [s for s in project.statements if doc is None or s.doc == doc]
    pairs, removed, added = match(old, new_statements)
    of_old, of_new = defaultdict(list), defaultdict(list)
    for i in project.items:
        if i.status != "rejected":
            of_old[i.statement].append(i)
    for i in new_items:
        of_new[i.statement].append(i)
    numbers, reworded, what_if = [], [], []
    for a, b in pairs:
        changed = _value_changes(of_old[a.id], of_new[b.id])
        for x, y in changed:
            numbers.append({"item": x.id, "name": x.name, "before": [x.op, x.value, x.unit], "after": [y.op, y.value, y.unit],
                            "page": b.page, "text": b.text, "old_text": a.text})
            if x.status == "accepted" and x.op == y.op:
                what_if.append(WhatIf(req_id=x.id, new_value=y.value, unit=y.unit))
        if not changed and re.sub(r"\W", "", _same(a)) != re.sub(r"\W", "", _same(b)):
            reworded.append({"id": a.id, "before": a.text, "after": b.text, "page": b.page})
    trial = project.model_copy(update={"what_if": what_if})
    return {"numbers": numbers, "reworded": reworded,
            "added": [{"text": s.text, "page": s.page, "ref": s.ref} for s in added],
            "removed": [{"id": s.id, "text": s.text, "page": s.page, "ref": s.ref} for s in removed],
            "same": sum(_same(a) == _same(b) for a, b in pairs),
            "what_if": [w.model_dump() for w in what_if], "budgets": evaluate_views(trial)}
