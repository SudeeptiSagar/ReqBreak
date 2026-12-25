"""Changes a person makes to a project. Plain functions, so the app stays thin."""
import re

from pydantic import ValidationError

from .engine import evaluate
from .engine.units import family, get_unit, number
from .extract.normalize import standard_unit
from .schema import Project, Requirement, WhatIf, number_text


def next_number(rows):
    """Next free number for REQ-001 or BUD-001 style ids."""
    used = [int(m[1]) for r in rows if (m := re.search(r"-(\d+)$", r.id))]
    return max(used, default=0) + 1


def _kind(op):
    return "value" if op == "==" else "limit"


def _named(name):
    if not name.strip():
        raise ValueError("Give it a name.")
    return name.strip()


def manual_item(project, name, op, value, unit):
    """A typed item. It starts accepted, because a person wrote it."""
    return Requirement(id=f"REQ-{next_number(project.items):03d}", name=_named(name), kind=_kind(op), op=op,
                       value=number_text(value), unit=standard_unit(unit), source="manual",
                       original_value=value.strip(), original_unit=unit.strip(), status="accepted")


def revise(item, name, op, value, unit, status):
    """Edited copy of an item. The original value, unit and quote never change."""
    return Requirement(**{**item.model_dump(), "name": _named(name), "kind": _kind(op), "op": op,
                          "value": number_text(value), "unit": standard_unit(unit), "status": status})


def replace_item(project, item):
    project.items = [item if i.id == item.id else i for i in project.items]


def add_new_items(project, items):
    """Add items, skipping ones already found in the same place. Returns how many were added."""
    def key(i):
        return i.doc, i.page, i.quote, i.original_value, i.original_unit, i.op
    known = {key(i) for i in project.items if i.source == "pdf"}
    number, fresh = next_number(project.items), []
    for item in items:
        if key(item) not in known:
            fresh.append(item.model_copy(update={"id": f"REQ-{number + len(fresh):03d}"}))
    project.items = [*project.items, *fresh]
    return len(fresh)


_WHOLE = re.compile(r"\b(?:system|total|overall|end[- ]to[- ]end|whole|combined|entire|complete)\b", re.I)


# Things that add up. Altitudes, speeds and temperatures do not.
_ADDS = set("mass weight power energy current time latency delay duration cost price memory storage length".split())
_DEMAND = re.compile(r"\b(?:shall|must|should|will)\b", re.I)
_SAME = {"weigh": "mass", "weighs": "mass", "weight": "mass", "draw": "power", "draws": "power", "respond": "time", "response": "time",
         "latency": "time", "delay": "time", "duration": "time"}


def _telling(name):
    return {_SAME.get(w, w) for w in re.findall(r"[a-z]{3,}", name.lower())} & _ADDS


def _demanded(item):
    """A sentence that asks for something, or an item a person added. Not a number from a story or an example."""
    return item.source != "pdf" or bool(_DEMAND.search(item.quote or ""))


def budget_ideas(project):
    """Budgets that look likely: (parts, limit) ids. Plain rules, and a person still decides.

    A limit on the whole system, plus two or more part limits of the same kind, on the same page or in the
    same group. Parts that share a measure with the limit, such as "mass", are preferred.
    """
    items = [i for i in project.items if i.status == "accepted" and _demanded(i)]
    used, ideas = {b.limit for b in project.budgets}, []
    group = {s.id: s.group for s in project.statements}
    for limit in items:
        if limit.op not in ("<", "<=") or limit.id in used or not _WHOLE.search(limit.name):
            continue
        kind = family(limit.unit)
        if kind.startswith("unknown") or not get_unit(limit.unit).can_sum:
            continue
        near = [i for i in items if i.op in ("<", "<=", "==") and not _WHOLE.search(i.name) and family(i.unit) == kind
                and ((i.source, i.doc, i.page) == (limit.source, limit.doc, limit.page)
                     or group.get(i.statement) and group.get(i.statement) == group.get(limit.statement))]
        telling = _telling(limit.name)
        alike = [i for i in near if telling & _telling(i.name)]
        own = [i for i in alike if group.get(i.statement) and group.get(i.statement) == group.get(limit.statement)]
        alike = own if len(own) > 1 else alike  # the chapter of the limit, before others on the same page
        # otherwise the same page, leaving out parts that name another measure
        parts = alike if len(alike) > 1 else [i for i in near if i.page == limit.page
                                              and (not telling or not _telling(i.name) or telling & _telling(i.name))]
        if len(parts) > 1:
            ideas.append(([i.id for i in parts], limit.id))
    return [*ideas, *_across_pages(items, used, {limit for _, limit in ideas})]


_MEASURE = re.compile(r"\b(mass|weight|power|cost|latency|delay)$", re.I)


def _across_pages(items, used, found):
    """Long specs give each subsystem its own chapter: "The EPS shall have a maximum mass of 366 kg" on page 51,
    and the limit for the whole on page 26. Only where the document has no closer match for that measure.
    """
    groups = {}
    for i in items:
        measure = _MEASURE.search(i.name)
        if measure and i.op in ("<", "<=") and i.source == "pdf" and get_unit(i.unit).can_sum:
            groups.setdefault((i.doc, measure[1].lower(), family(i.unit)), []).append(i)
    ideas = []
    for rows in groups.values():
        size = {i.id: get_unit(i.unit).to_base(number(i.value)) for i in rows}
        limit = max(rows, key=lambda i: size[i.id])
        parts = list({i.name.lower(): i for i in rows if size[i.id] < size[limit.id]}.values())
        if len(parts) > 2 and _WHOLE.search(limit.name) and not found & set(size) and not used & set(size):
            ideas.append(([i.id for i in parts], limit.id))
    return ideas


def may_add_up(project):
    """Whether accepting every value could give a budget. If not, the screens say so and do not ask for more review."""
    ready = [i.model_copy(update={"status": "accepted"}) for i in project.items if i.status != "rejected"]
    return bool(project.budgets or budget_ideas(project.model_copy(update={"items": ready})))


def set_what_if(project, req_id, value, unit):
    """Add or replace the what-if change for one item. The saved value stays as it is."""
    change = WhatIf(req_id=req_id, new_value=value, unit=standard_unit(unit))
    project.what_if = [*(w for w in project.what_if if w.req_id != req_id), change]


def save_text(project):
    return project.model_dump_json(indent=2)


def open_text(data):
    """Read a saved project. Raises ValueError with a message that is safe to show."""
    try:
        project = Project.model_validate_json(data)
        evaluate(project)
    except ValidationError as error:
        first = error.errors()[0]
        where = " > ".join(str(p) for p in first["loc"]) or "file"
        raise ValueError(f"This is not a valid ReqBreak project ({where}: {first['msg']}).") from None
    except ValueError as error:
        raise ValueError(f"This project cannot be opened: {error}.") from None
    return project


def explain(error):
    """Short text for a ValueError, including pydantic's long ones."""
    if isinstance(error, ValidationError):
        return error.errors()[0]["msg"].removeprefix("Value error, ")
    return str(error)
