"""Import budgets from a CSV file.

    budget,role,name,op,value,unit
    end-to-end response,term,sensor,<=,5,ms
    end-to-end response,limit,response limit,<=,20,ms

Everything arrives as a suggestion: a person still accepts items and confirms budgets.
"""
import csv
import io

from .extract.normalize import standard_unit
from .schema import Budget, Requirement, number_text

COLUMNS = ["budget", "role", "name", "op", "value", "unit"]


def import_budgets(data, first_item=1, first_budget=1):
    """Return (items, budgets). Raises ValueError naming the line that is wrong."""
    if isinstance(data, (bytes, bytearray)):
        try:
            data = bytes(data).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("Save the file as CSV UTF-8, then try again.") from None
    reader = csv.DictReader(io.StringIO(data.lstrip("\ufeff"), newline=""))
    reader.fieldnames = [(name or "").strip().lower() for name in reader.fieldnames or []]
    missing = [c for c in COLUMNS if c not in reader.fieldnames]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}. Needed: {', '.join(COLUMNS)}.")

    items, groups = [], {}
    for row in reader:
        cell = {c: (row[c] or "").strip() for c in COLUMNS}
        if not any(cell.values()):
            continue
        try:
            if not cell["budget"] or not cell["name"]:
                raise ValueError("budget and name cannot be empty")
            if cell["role"].lower() not in ("term", "limit"):
                raise ValueError("role must be term or limit")
            if cell["op"] not in ("==", "<", "<=", ">", ">="):
                raise ValueError("op must be ==, <, <=, > or >=")
            item = Requirement(
                id=f"REQ-{first_item + len(items):03d}", name=cell["name"],
                kind="value" if cell["op"] == "==" else "limit", op=cell["op"],
                value=number_text(cell["value"]), unit=standard_unit(cell["unit"]), source="csv",
                original_value=cell["value"], original_unit=cell["unit"])
            group = groups.setdefault(cell["budget"], {"term": [], "limit": []})
            group[cell["role"].lower()].append(item)
            if len(group["limit"]) > 1:
                raise ValueError(f"budget {cell['budget']!r} already has a limit")
            if cell["role"].lower() == "limit" and item.kind != "limit":
                raise ValueError("a limit needs <, <=, > or >=")
        except ValueError as error:
            raise ValueError(f"Line {reader.line_num}: {error}") from None
        items.append(item)

    budgets = []
    for name, group in groups.items():
        if not group["term"] or not group["limit"]:
            raise ValueError(f"Budget {name!r} needs at least one term and one limit.")
        budgets.append(Budget(id=f"BUD-{first_budget + len(budgets):03d}", name=name,
                              terms=[i.id for i in group["term"]], limit=group["limit"][0].id))
    if not budgets:
        raise ValueError("The file has no rows.")
    return items, budgets
