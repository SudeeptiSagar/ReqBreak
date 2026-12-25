"""Changes a person makes to a project. No screen code here, so it can be tested alone.

Every function returns new objects or raises ValueError with a message that is safe to show.
"""
from .engine.units import get_unit
from .extract.normalize import standard_unit
from .schema import Project, Requirement, WhatIf, number_text


def next_number(rows):
    """Number for the next REQ or BUD id. Never reuses the number of an existing row."""
    return max((int(tail) for tail in (r.id.rpartition("-")[2] for r in rows) if tail.isdecimal()), default=0) + 1


def _typed(value, unit):
    value = value.strip()
    if not value:
        raise ValueError("Enter a number.")
    try:
        number = number_text(value)
    except ValueError:
        raise ValueError(f"{value!r} is not a number.") from None
    if not unit.strip():
        raise ValueError("Enter a unit, such as ms, W or %.")
    try:
        short = standard_unit(unit)
        get_unit(short)
    except ValueError:
        raise ValueError(f"{unit.strip()!r} is not a unit ReqBreak knows.") from None
    return number, short


def _named(name):
    name = " ".join(name.split())
    if not name:
        raise ValueError("Enter a name.")
    return name


def manual_item(project, name, op, value, unit):
    """A person typed it, so it starts as accepted."""
    number, short = _typed(value, unit)
    return Requirement(id=f"REQ-{next_number(project.items):03d}", name=_named(name),
                       kind="value" if op == "==" else "limit", op=op, value=number, unit=short, source="manual",
                       original_value=value.strip(), original_unit=unit.strip(), status="accepted")


def changed_item(item, name, op, value, unit, status):
    """Edited copy. The original value, unit and quote never change."""
    number, short = (item.value, item.unit) if (value, unit) == (item.value, item.unit) else _typed(value, unit)
    return Requirement.model_validate({**item.model_dump(), "name": _named(name), "op": op, "value": number,
                                       "unit": short, "kind": "value" if op == "==" else "limit", "status": status})


def new_only(project, items):
    """Leave out suggestions already in the project, so reading a PDF twice adds nothing."""
    def key(i):
        return i.doc, i.page, i.quote, i.original_value, i.original_unit

    # Compared by what the PDF says, because a person may have edited the rest. A sentence can
    # hold the same number twice, so count them instead of using a set.
    left = [key(i) for i in project.items if i.source == "pdf"]
    fresh, number = [], next_number(project.items)
    for item in items:
        if key(item) in left:
            left.remove(key(item))
        else:
            fresh.append(item.model_copy(update={"id": f"REQ-{number + len(fresh):03d}"}))
    return fresh


def what_if(item, value, unit):
    number, short = _typed(value, unit)
    if get_unit(short).family != get_unit(item.unit).family:
        raise ValueError(f"{item.name} is in {item.unit}, so it cannot change to {short}.")
    return WhatIf(req_id=item.id, new_value=number, unit=short)


def open_project(data):
    """Read a saved project file."""
    try:
        project = Project.model_validate_json(data)
    except ValueError:
        raise ValueError("This is not a ReqBreak project file, or it is damaged.") from None
    known = {i.id for i in project.items}
    if any(w.req_id not in known for w in project.what_if):
        raise ValueError("This project has a what-if change for an item that does not exist.")
    return project
