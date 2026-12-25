"""Markdown report. It prints results the engine worked out and never calculates."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from .engine import evaluate
from .engine.units import show
from .quality import check_wording
from .schema import Project

STATUS = {"ok": "OK", "break": "BREAKS", "incomplete": "Incomplete", "error": "Error"}


@dataclass(frozen=True)
class ResultRow:
    """One budget result, as text exactly as shown on screen."""
    budget_id: str
    status: str  # ok, break, incomplete or error
    total: Optional[str] = None
    limit: Optional[str] = None
    margin: Optional[str] = None
    message: str = ""


def result_row(result):
    """Turn one engine result into report text. Use the same function for the screen."""
    if result.total is None:
        return ResultRow(result.budget_id, result.status, message=result.message)
    return ResultRow(result.budget_id, result.status, f"{show(result.total)} {result.unit}",
                     result.calculation.rpartition("limit ")[2], f"{show(result.margin)} {result.unit}", result.message)


def project_report(project: Project, title="ReqBreak report", now=None):
    """Run the engine and write the report, so it always matches the saved project."""
    changes = evaluate(project)
    after = [result_row(c.after) for c in changes] if project.what_if else None
    return markdown_report(project, [result_row(c.before) for c in changes], after, title, now)


def _cell(text):
    return " ".join(str(text).split()).replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;")


def _table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return "\n".join(lines) if rows else "None."


def _source(item):
    if item.source == "pdf":
        return f"{item.doc}, page {item.page}"
    return "added by hand" if item.source == "manual" else "CSV import"


def _results(project, results):
    names = {b.id: b.name for b in project.budgets}
    return _table(["Budget", "Result", "Total", "Limit", "Margin", "Note"], [
        [names.get(r.budget_id, r.budget_id), STATUS.get(r.status, r.status), r.total or "-", r.limit or "-",
         r.margin or "-", r.message] for r in results])


def markdown_report(project: Project, results, what_if_results=None, title="ReqBreak report", now=None):
    """results: saved values. what_if_results: after the project's what-if changes."""
    items = {i.id: i for i in project.items}
    when = (now or datetime.now()).strftime("%d %b %Y, %H:%M")
    parts = [f"# {_cell(title)}", f"Made on {when}. Only accepted items and confirmed budgets are used.",
             "## Results with saved values", _results(project, results)]
    if project.what_if:
        parts += ["## What-if changes", _table(["Item", "Name", "Saved", "Changed to"], [
            [w.req_id, items[w.req_id].name if w.req_id in items else "?",
             f"{items[w.req_id].value} {items[w.req_id].unit}" if w.req_id in items else "?",
             f"{w.new_value} {w.unit}"] for w in project.what_if])]
        if what_if_results is not None:
            parts += ["## Results after the changes", _results(project, what_if_results)]
    used = list(dict.fromkeys(i for b in project.budgets for i in [*b.terms, b.limit]))
    parts += ["## Budgets", _table(["Budget", "Terms", "Limit", "Confirmed"], [
        [b.name, " + ".join(b.terms), b.limit, "yes" if b.confirmed else "no"] for b in project.budgets])]
    parts += ["## Sources", _table(["Item", "Name", "Rule", "First written as", "Status", "Source", "Quote"], [
        [i.id, i.name, f"{i.op} {i.value} {i.unit}", f"{i.original_value} {i.original_unit}", i.status,
         _source(i), i.quote or "-"] for i in (items[k] for k in used if k in items)])]
    rest = [i for i in project.items if i.status == "accepted" and i.id not in used]
    if rest:
        parts += ["## Accepted but not in a budget", _table(["Item", "Name", "Rule", "Source"], [
            [i.id, i.name, f"{i.op} {i.value} {i.unit}", _source(i)] for i in rest])]
    parts += _links(project)
    parts += _wording(project)
    return "\n\n".join(parts) + "\n"


def _links(project):
    """What the changes reach, and every link between requirements that a person accepted."""
    from .chain import chain  # chain also uses this file
    rows, parts = {s.id: s for s in project.statements}, []

    def name(i):
        return rows[i].ref or i
    links = [x for x in project.links if x.status == "accepted" and x.a in rows and x.b in rows]
    if project.what_if and links:
        reached = [t for t in chain(project)["texts"] if t["id"] in rows]
        if reached:
            parts += [f"## Requirements to check again ({len(reached)})", _table(["Requirement", "Steps away", "Reached through", "Source", "Text"], [
                [name(t["id"]), t["step"], name(t["from"]), f"{rows[t['id']].doc}, page {rows[t['id']].page}", rows[t["id"]].text] for t in reached])]
    if links:
        words = {"depends": "needs", "conflict": "conflicts with", "duplicate": "repeats"}
        parts += [f"## Links between requirements ({len(links)})", _table(["Requirement", "Link", "Requirement", "Words that show it"], [
            [name(x.a), words[x.kind], name(x.b), x.quote or "-"] for x in links])]
    return parts


def _wording(project):
    """Conflicts and unclear wording, for projects read from a document."""
    from .analysis import find_conflicts  # analysis also uses this file
    parts = []
    items = {i.id: i for i in project.items}
    conflicts = find_conflicts(project)
    if conflicts:
        rows = []
        for conflict in conflicts:
            pair = [items[i] for i in conflict["items"]]
            rows.append([" and ".join(f"{i.name} {i.op} {i.value} {i.unit}" for i in pair), conflict["why"],
                         " and ".join(_source(i) for i in pair)])
        parts += ["## Possible conflicts", _table(["Values", "Why", "Source"], rows)]
    rows = []
    for s in project.statements:
        for flag in check_wording(s.text):
            if f"{flag.kind}:{flag.words.lower()}" not in s.ignored:
                rows.append([s.ref or s.id, f"{s.doc}, page {s.page}", flag.words, flag.ask, s.text])
    if rows:
        parts += [f"## Unclear wording ({len(rows)})",
                  _table(["Requirement", "Source", "Words", "Question to answer", "Text"], rows)]
    return parts
