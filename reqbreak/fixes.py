"""Small changes that repair a broken budget. Plain maths, and every answer is checked by the engine first."""
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from fractions import Fraction

from .engine import evaluate
from .engine.units import get_unit, number
from .schema import WhatIf

MOST = 6


def _places(text):
    return max(0, -Decimal(text).as_tuple().exponent)


def _round(value, places, down):
    """A decimal on the safe side of an exact fraction."""
    step = Decimal(1).scaleb(-places)
    scaled = value * 10**places
    whole = scaled.numerator // scaled.denominator if down else -(-scaled.numerator // scaled.denominator)
    return format((Decimal(whole) * step).quantize(step, ROUND_FLOOR if down else ROUND_CEILING), "f")


class _Budget:
    """One budget with the numbers now on trial, in base units."""

    def __init__(self, project, budget):
        items, trial = {i.id: i for i in project.items}, {w.req_id: w for w in project.what_if}
        self.budget, self.op = budget, items[budget.limit].op
        self.now = {}
        for i in [*budget.terms, budget.limit]:
            value, unit = (trial[i].new_value, trial[i].unit) if i in trial else (items[i].value, items[i].unit)
            self.now[i] = (value, unit, get_unit(unit))
        self.size = {i: u.to_base(number(v)) for i, (v, _, u) in self.now.items()}
        self.less = self.op in ("<", "<=")  # parts must shrink, or the limit must grow
        self.strict = self.op in ("<", ">")
        total = sum(self.size[t] for t in budget.terms)
        self.gap = total - self.size[budget.limit] if self.less else self.size[budget.limit] - total

    def moved(self, item_id, target, down):
        """The new number for one item, rounded to the safe side with as few decimals as the document uses."""
        value, text, unit = self.now[item_id]
        exact, places = unit.from_base(target), _places(value)
        finest = places + 4
        while places <= finest:
            new = _round(exact, places, down)
            if self.strict and number(new) == exact:
                new = str(Decimal(new) + (Decimal(-1) if down else 1) * Decimal(1).scaleb(-places))
            shift = abs(number(new) - number(value))
            if shift and (number(new) > 0 or number(value) <= 0) and shift <= max(abs(exact - number(value)) * Fraction(3, 2), Fraction(1, 10**(places if exact == number(value) else finest))):
                return WhatIf(req_id=item_id, new_value=new, unit=text)
            places += 1
        return None


def fixes(project, budget_id, fixed=()):
    """Ways to repair one budget, best first. fixed: items that must stay as they are.

    A way is {"kind", "changes", "percent", "also": budgets it would newly break}.
    """
    budget = next((b for b in project.budgets if b.id == budget_id), None)
    if budget is None:
        raise ValueError("That budget does not exist.")
    before = {c.after.budget_id: c.after for c in evaluate(project)}
    if before[budget_id].status != "break":
        return []
    b, fixed = _Budget(project, budget), set(fixed)
    # A part that is itself "at least" or "at most" moves the same way: smaller for a maximum, larger for a minimum.
    free, sign = [t for t in dict.fromkeys(budget.terms) if t not in fixed], -1 if b.less else 1
    times = {t: budget.terms.count(t) for t in free}
    ways = []
    for t in free:  # one part does all the work
        ways.append(("one", [b.moved(t, b.size[t] + sign * b.gap / times[t], b.less)]))
    pool = sum(b.size[t] * times[t] for t in free)
    if len(free) > 1 and pool > 0:  # every part gives the same share
        share = b.gap / pool
        if not b.less or share < 1:
            ways.append(("all", [b.moved(t, b.size[t] * (1 + sign * share), b.less) for t in free if b.size[t]]))
        big = sorted(free, key=lambda t: -b.size[t])[:2]
        pair = sum(b.size[t] * times[t] for t in big)
        if len(free) > 2 and pair > 0 and (not b.less or b.gap / pair < 1):
            ways.append(("two", [b.moved(t, b.size[t] * (1 + sign * b.gap / pair), b.less) for t in big]))
    if budget.limit not in fixed:
        ways.append(("limit", [b.moved(budget.limit, b.size[budget.limit] - sign * b.gap, not b.less)]))

    found = []
    for kind, changes in ways:
        if not changes or None in changes:
            continue
        touched = {c.req_id for c in changes}
        trial = project.model_copy(update={"what_if": [*(w for w in project.what_if if w.req_id not in touched), *changes]})
        after = {c.after.budget_id: c.after for c in evaluate(trial)}
        if after[budget_id].status != "ok":
            continue
        percent = max(abs(number(c.new_value) - number(b.now[c.req_id][0])) / abs(number(b.now[c.req_id][0])) if number(b.now[c.req_id][0]) else Fraction(1)
                      for c in changes)
        found.append({"kind": kind, "percent": float(100 * percent),
                      "changes": [{**c.model_dump(), "old": f"{b.now[c.req_id][0]} {c.unit}"} for c in changes],
                      "also": [k for k, r in after.items() if r.status == "break" and before[k].status != "break"],
                      "repairs": [k for k, r in after.items() if k != budget_id and r.status == "ok" and before[k].status == "break"]})
    # Repairs that break nothing else come first, then one smaller change before many.
    found.sort(key=lambda w: (len(w["also"]) > 0, w["kind"] == "limit", len(w["changes"]) > 2, w["percent"]))
    keep, singles = [], 0
    for w in found:
        singles += w["kind"] == "one"
        if w["kind"] != "one" or singles <= 3:
            keep.append(w)
    return keep[:MOST]
