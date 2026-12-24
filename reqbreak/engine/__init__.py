"""Budget checks (PRD section 4). Plain maths, no model, no rounding."""
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from reqbreak.schema import Budget, Project

from .units import get_unit, number, show

_ALLOWED_TERMS = {"<=": {"==", "<", "<="}, "<": {"==", "<", "<="},
                  ">=": {"==", ">", ">="}, ">": {"==", ">", ">="}}


@dataclass(frozen=True)
class Result:
    """status: ok, break, incomplete (needs a person) or error (cannot be calculated).

    total and margin are exact and in the limit's unit. They are None unless ok or break.
    """
    budget_id: str
    status: str
    message: str
    calculation: str = ""
    unit: str = ""
    total: Optional[Fraction] = None
    margin: Optional[Fraction] = None
    changed: list = field(default_factory=list)


@dataclass(frozen=True)
class Change:
    before: Result
    after: Result

    @property
    def newly_broken(self):
        return self.before.status == "ok" and self.after.status == "break"


def _check(budget: Budget, items, overrides) -> Result:
    def stop(status, message):
        return Result(budget.id, status, message)

    if not budget.confirmed:
        return stop("incomplete", "budget is not confirmed")
    for item_id in [*budget.terms, budget.limit]:
        if item_id not in items:
            return stop("incomplete", f"{item_id} does not exist")
        if items[item_id].status != "accepted":
            return stop("incomplete", f"{item_id} is {items[item_id].status}, not accepted")

    limit = items[budget.limit]
    if limit.kind != "limit":
        return stop("error", f"{limit.id} is a value, not a limit")
    if budget.limit in budget.terms:
        return stop("error", f"{limit.id} cannot be both a term and the limit")
    for item_id in budget.terms:
        if items[item_id].op not in _ALLOWED_TERMS[limit.op]:
            return stop("error", f"{item_id} uses {items[item_id].op}, which cannot be checked against {limit.op}")

    def amount(item_id):
        change = overrides.get(item_id)
        return (change.new_value, change.unit) if change else (items[item_id].value, items[item_id].unit)

    limit_value, limit_text = amount(budget.limit)
    try:
        limit_unit = get_unit(limit_text)
        total = Fraction(0)
        for item_id in budget.terms:
            value, text = amount(item_id)
            unit = get_unit(text)
            if unit.family != limit_unit.family:
                return stop("error", f"{item_id} is in {text}, which cannot be compared with {limit_text}")
            if len(budget.terms) > 1 and not (unit.can_sum and limit_unit.can_sum):
                return stop("error", f"{text if not unit.can_sum else limit_text} values cannot be added together")
            total += unit.to_base(number(value))
    except ValueError as error:
        return stop("error", str(error))

    total = limit_unit.from_base(total)
    bound = number(limit_value)
    margin = bound - total if limit.op in ("<", "<=") else total - bound
    broken = margin < 0 or (margin == 0 and limit.op in ("<", ">"))
    if margin < 0:
        message = f"{'over' if limit.op in ('<', '<=') else 'short'} by {show(-margin)} {limit_text}"
    elif broken:
        side = "less" if limit.op == "<" else "more"
        message = f"must be {side} than {limit_value} {limit_text}, but is exactly that"
    else:
        message = f"{show(margin)} {limit_text} to spare"
    parts = " + ".join(" ".join(amount(i)) for i in budget.terms)
    return Result(budget.id, "break" if broken else "ok", message,
                  f"{parts} = {show(total)} {limit_text}; limit {limit.op} {limit_value} {limit_text}",
                  limit_text, total, margin, [i for i in dict.fromkeys([*budget.terms, budget.limit]) if i in overrides])


def evaluate(project: Project) -> list[Change]:
    """Check every budget before and after the project's what-if changes.

    Never edits the project. If one item is changed twice, the last change wins.
    """
    items = {item.id: item for item in project.items}
    overrides = {change.req_id: change for change in project.what_if}
    unknown = sorted(set(overrides) - set(items))
    if unknown:
        raise ValueError(f"what-if changes an item that does not exist: {', '.join(unknown)}")
    return [Change(_check(b, items, {}), _check(b, items, overrides)) for b in project.budgets]


def edit_budget(budget: Budget, *, terms=None, limit=None) -> Budget:
    """Changed copy of a budget. Changing its terms or limit means it must be confirmed again."""
    new_terms = budget.terms if terms is None else list(terms)
    new_limit = budget.limit if limit is None else limit
    same = new_terms == budget.terms and new_limit == budget.limit
    return Budget(id=budget.id, name=budget.name, terms=new_terms, limit=new_limit,
                  confirmed=budget.confirmed and same)
