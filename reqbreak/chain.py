"""How far one change travels. Plain code only.

Numbers: when a changed part pushes a budget past its limit, that limit would have to move too. If the limit
is itself a part of another budget, the other budget is checked with the moved limit, and so on.
Text: every requirement that is linked to a changed one, then the ones linked to those.
"""
from collections import defaultdict

from .engine import evaluate
from .engine.units import show
from .report import result_row
from .schema import WhatIf

MOST = 300


def _would_need(result, limit):
    """The smallest move of the limit that lets this total pass, as text in the limit's unit. None if it has no exact decimal."""
    text = show(result.total)
    return None if text.startswith("about") or limit.op in ("<", ">") else text


def _numbers(project):
    items = {i.id: i for i in project.items}
    changed = {w.req_id: w for w in project.what_if}
    moved, reached = dict(changed), {}
    users = defaultdict(list)
    for n, b in enumerate(project.budgets):
        for t in [*b.terms, b.limit]:
            users[t].append(n)
    wave, step = list(changed), 0
    while wave and step < 12:
        step += 1
        trial = project.model_copy(update={"what_if": list(moved.values())})
        results, following = evaluate(trial), []
        for item_id in wave:
            for n in users[item_id]:
                budget, change = project.budgets[n], results[n]
                if budget.id in reached or change.after.total is None:
                    continue
                broken = change.after.status == "break"
                need = _would_need(change.after, items[budget.limit]) if broken else None
                reached[budget.id] = {"budget": budget.id, "step": step, "because": item_id, "broken": broken,
                                      "message": result_row(change.after).message, "limit": budget.limit,
                                      "needs": f"{need} {change.after.unit}" if need else None}
                feeds = any(budget.limit in b.terms for b in project.budgets if b.id != budget.id)
                if broken and need and feeds and budget.limit not in moved:
                    moved[budget.limit] = WhatIf(req_id=budget.limit, new_value=need, unit=change.after.unit)
                    following.append(budget.limit)
        wave = following
    return list(reached.values()), [k for k in moved if k not in changed]


def _texts(project, start):
    """Everything linked to these requirements, nearest first. Only links a person accepted count."""
    known, near = {s.id for s in project.statements}, defaultdict(list)
    for n, link in enumerate(project.links):
        if link.status != "accepted" or link.a not in known or link.b not in known:
            continue
        near[link.b].append((link.a, n))
        if link.kind != "depends":  # a repeat or a conflict works both ways
            near[link.a].append((link.b, n))
    seen, found, wave, step = set(start), [], list(start), 0
    while wave and len(found) < MOST:
        step, following = step + 1, []
        for here in wave:
            for other, n in near[here]:
                if other not in seen:
                    seen.add(other)
                    following.append(other)
                    found.append({"id": other, "from": here, "step": step, "link": n})
        wave = following
    return found[:MOST]


def chain(project, start=()):
    """What the project's what-if changes reach. start: requirements to follow even without a new number."""
    items = {i.id: i for i in project.items}
    budgets, moved = _numbers(project)
    origin = [items[i].statement for i in [*(w.req_id for w in project.what_if), *moved] if i in items and items[i].statement]
    return {"budgets": budgets, "moved": moved, "texts": _texts(project, list(dict.fromkeys([*start, *origin])))}
