"""Dependency graph as Graphviz text: requirement -> budget -> limit."""
from .engine import evaluate

_COLOURS = {"ok": ("#e7f4ea", "#2e7d32"), "break": ("#fde7e7", "#c62828"),
            "incomplete": ("#f1f1f1", "#8a8a8a"), "error": ("#fff4e0", "#b26a00")}
_PLAIN = ("#ffffff", "#5b6b7f")


def _text(value):
    value = " ".join(str(value).split())
    if len(value) > 42:
        value = value[:41] + "\u2026"
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _node(name, lines, colours, shape, thick=False):
    fill, line = colours
    label = "\\n".join(_text(x) for x in lines)
    return (f'  "{_text(name)}" [label="{label}", shape={shape}, fillcolor="{fill}", color="{line}", '
            f'penwidth={2.4 if thick else 1.2}];')


def dependency_graph(project):
    """Colours show the result after any what-if changes. Changed items have a thick border."""
    results = {c.after.budget_id: c.after for c in evaluate(project)}
    items = {i.id: i for i in project.items}
    changes = {w.req_id: w for w in project.what_if}
    limits = {b.limit for b in project.budgets}
    broken = {b.limit for b in project.budgets if results[b.id].status == "break"}
    nodes, edges = [], []
    for item_id in dict.fromkeys(i for b in project.budgets for i in [*b.terms, b.limit]):
        item, change = items.get(item_id), changes.get(item_id)
        if item is None:
            nodes.append(_node(item_id, [item_id, "missing"], _COLOURS["error"], "box"))
            continue
        rule = f"{item.op} {item.value} {item.unit}"
        if change:
            rule += f" \u2192 {change.new_value} {change.unit}"
        colours = _COLOURS["break"] if item_id in broken else _PLAIN
        nodes.append(_node(item_id, [item.name, rule], colours, "octagon" if item_id in limits else "box",
                           thick=change is not None or item_id in broken))
    for budget in project.budgets:
        result = results[budget.id]
        red = result.status == "break"
        nodes.append(_node(budget.id, [budget.name, result.message], _COLOURS[result.status], "ellipse", red))
        edges += [f'  "{_text(t)}" -> "{_text(budget.id)}";' for t in budget.terms]
        style = ' [color="#c62828", penwidth=2.4]' if red else ""
        edges.append(f'  "{_text(budget.id)}" -> "{_text(budget.limit)}"{style};')
    return "\n".join(["digraph {", "  rankdir=LR;", '  bgcolor="transparent";',
                      '  node [style="filled", fontname="Arial", fontsize=12, fontcolor="#1b1f24"];',
                      '  edge [color="#7a8796"];', *nodes, *edges, "}"])
