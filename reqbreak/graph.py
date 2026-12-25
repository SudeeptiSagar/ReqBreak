"""Dependency graph: requirement -> budget -> limit, as Graphviz text."""
import textwrap

from .engine import evaluate

_BROKEN = 'color="#b91c1c", fillcolor="#fecaca", fontcolor="#7f1d1d", penwidth=2.5'
_PLAIN = 'color="#64748b", fillcolor="#f8fafc", fontcolor="#0f172a"'
_CHANGED = 'color="#2563eb", fillcolor="#dbeafe", fontcolor="#1e3a8a", penwidth=2.5'
_UNKNOWN = 'color="#64748b", fillcolor="#e2e8f0", fontcolor="#334155", style="filled,dashed"'


def _quoted(*lines):
    safe = (" ".join(str(line).split()).replace("\\", "\\\\").replace('"', '\\"') for line in lines if line)
    return '"' + "\\n".join(safe) + '"'


def _name(text):
    return textwrap.wrap(text, 26)[:3] or ["?"]


def to_dot(project):
    """Only confirmed budgets are drawn. Returns "" when there are none."""
    budgets = {b.id: b for b in project.budgets if b.confirmed}
    results = {c.after.budget_id: c.after for c in evaluate(project) if c.after.budget_id in budgets}
    if not budgets:
        return ""
    items = {i.id: i for i in project.items}
    changes = {w.req_id: w for w in project.what_if}
    broken_limits = {b.limit for b in budgets.values() if results[b.id].status == "break"}
    lines = ["digraph {", 'rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.7;',
             'node [fontname="Arial", fontsize=12, style=filled, margin="0.15,0.08"];',
             'edge [color="#64748b"];']

    for item_id in dict.fromkeys(i for b in budgets.values() for i in [*b.terms, b.limit]):
        item, change = items.get(item_id), changes.get(item_id)
        if item is None:
            lines.append(f"{_quoted(item_id)} [shape=box, label={_quoted(item_id, 'missing')}, {_UNKNOWN}];")
            continue
        rule = f"{item.op} {item.value} {item.unit}"
        if change:
            rule += f" \u2192 {change.new_value} {change.unit}"
        look = _BROKEN if item_id in broken_limits else _CHANGED if change else _PLAIN
        lines.append(f"{_quoted(item_id)} [shape=box, label={_quoted(*_name(item.name), rule, item_id)}, {look}];")

    for budget in budgets.values():
        result = results[budget.id]
        look = {"break": _BROKEN, "ok": _PLAIN}.get(result.status, _UNKNOWN)
        note = {"break": f"BREAKS: {result.message}", "ok": f"OK: {result.message}"}.get(
            result.status, "cannot be calculated" if result.status == "error" else "incomplete")
        lines.append(f"{_quoted(budget.id)} [shape=ellipse, label={_quoted(*_name(budget.name), note)}, {look}];")
        red = ' [color="#b91c1c", penwidth=2.5]' if result.status == "break" else ""
        lines += [f"{_quoted(term)} -> {_quoted(budget.id)};" for term in dict.fromkeys(budget.terms)]
        lines.append(f"{_quoted(budget.id)} -> {_quoted(budget.limit)}{red};")
    return "\n".join([*lines, "}"])
