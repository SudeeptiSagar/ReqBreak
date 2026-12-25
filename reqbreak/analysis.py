"""Everything the screen shows about a project, worked out by plain code."""
import re
from collections import defaultdict
from fractions import Fraction

from .chain import chain
from .engine import evaluate
from .engine.units import get_unit, number, show
from .project import budget_ideas, may_add_up
from .quality import check_wording
from .report import result_row
from .types import type_of

_TOKEN = re.compile(r"[a-z]{2,}")
_FILL = set("the of to and in on at by be is are for an or as with shall must should will that this it its from".split())


def _stem(word):
    return word[:-1] if word.endswith("s") and not word.endswith("ss") else word


def _side(op):
    return {"<": "max", "<=": "max", ">": "min", ">=": "min"}.get(op, "is")


def _reach(value, part_unit, limit_unit, margin, side):
    """How far one part can go, in its own unit, if nothing else changes. None if it cannot fix a break alone."""
    move = margin * limit_unit.scale / part_unit.scale
    end = value + move if side == "max" else value - move
    return end if end >= 0 or value < 0 else None


def budget_view(budget, change, items, overrides):
    """One budget with every number as text (exact) and as a float (only for drawing)."""
    row, before = result_row(change.after), result_row(change.before)
    view = {"id": budget.id, "status": row.status, "message": row.message, "total": row.total, "limit": row.limit,
            "margin": row.margin, "calculation": change.after.calculation, "newly_broken": change.newly_broken,
            "before": {"status": before.status, "message": before.message, "total": before.total}, "parts": []}
    if change.before.total is not None and change.before.unit == change.after.unit:
        view["before"]["total_number"] = float(change.before.total)
    if change.after.total is None:
        return view

    def amount(item_id):
        w = overrides.get(item_id)
        return (w.new_value, w.unit) if w else (items[item_id].value, items[item_id].unit)

    value, text = amount(budget.limit)
    unit, bound = get_unit(text), number(value)
    view |= {"unit": text, "side": _side(items[budget.limit].op), "limit_number": float(bound),
             "total_number": float(change.after.total), "margin_number": float(change.after.margin),
             "used": float(change.after.total / bound) if bound > 0 else None}
    for item_id in budget.terms:
        value, text = amount(item_id)
        own = get_unit(text)
        size = unit.from_base(own.to_base(number(value)))
        end = _reach(number(value), own, unit, change.after.margin, view["side"])
        view["parts"].append({"id": item_id, "number": float(size), "text": f"{show(size)} {view['unit']}",
                              "reach": f"{show(end)} {text}" if end is not None else None})
    return view


def evaluate_views(project):
    items = {i.id: i for i in project.items}
    overrides = {w.req_id: w for w in project.what_if}
    return [budget_view(b, c, items, overrides) for b, c in zip(project.budgets, evaluate(project))]


def _key_words(text):
    return frozenset(_stem(t) for t in _TOKEN.findall(re.sub(r"[-+]?\d[\d.,]*", " ", text.lower())) if t not in _FILL)


def find_conflicts(project):
    """The same thing given two different limits. Only near-identical wording counts, to avoid false alarms."""
    said = {s.id: s.text for s in project.statements}
    rows, buckets, place = [], defaultdict(list), defaultdict(int)
    for item in project.items:
        if item.status == "rejected" or item.kind != "limit":
            continue
        text = said.get(item.statement) or item.quote
        words = _key_words(text) if text else frozenset()
        if len(words) < 4:
            words = _key_words(item.name) if not text else frozenset()
        if len(words) < 2:
            continue
        try:
            unit = get_unit(item.unit)
        except ValueError:
            continue
        side = _side(item.op)
        key = (item.statement or item.id, unit.family, side)
        rows.append((item, words, unit, side, place[key]))  # compare first with first, second with second
        place[key] += 1
        buckets[unit.family].append(len(rows) - 1)
    found, told = [], set()
    for same in buckets.values():
        holders = defaultdict(list)
        for n in same:
            for w in rows[n][1]:
                holders[w].append(n)
        for n in same:
            item, words, unit, one, nth = rows[n]
            shared = defaultdict(int)
            for w in words:
                if len(holders[w]) <= 60:  # very common words say little
                    for other in holders[w]:
                        if other > n:
                            shared[other] += 1
            for other in shared:
                item2, words2, unit2, two, nth2 = rows[other]
                if item.statement and item.statement == item2.statement or nth != nth2:
                    continue
                if ("not" in words) != ("not" in words2) or len(words & words2) < 0.86 * len(words | words2):
                    continue
                a, b = unit.to_base(number(item.value)), unit2.to_base(number(item2.value))
                if one == two and a != b:
                    why = "Two different limits for the same thing."
                elif one != two and (a < b if one == "max" else b < a):
                    why = "These cannot both be true."
                else:
                    continue
                pair = (item.statement or item.id, item2.statement or item2.id)
                if pair in told:
                    continue
                told.add(pair)
                found.append({"items": [item.id, item2.id], "why": why})
    return found[:200]


def analyse(project):
    flags = {}
    for s in project.statements:
        rows = [{"kind": f.kind, "words": f.words, "start": f.start, "end": f.end, "ask": f.ask}
                for f in check_wording(s.text) if f"{f.kind}:{f.words.lower()}" not in s.ignored]
        if rows:
            flags[s.id] = rows
    return {"budgets": evaluate_views(project), "flags": flags, "conflicts": find_conflicts(project), "chain": chain(project), "adds_up": may_add_up(project),
            "types": {s.id: kind for s in project.statements if not s.type and (kind := type_of(s.text))},
            "ideas": [{"terms": terms, "limit": limit} for terms, limit in budget_ideas(project)]}
