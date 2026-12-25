"""Runs the real map.js in Node, with a tiny stand-in for the page. Skipped where Node is not installed."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from reqbreak.analysis import evaluate_views
from reqbreak.sample import load_sample
from reqbreak.schema import WhatIf

MAP = Path(__file__).resolve().parents[1] / "reqbreak/web/static/map.js"
STAND_IN = """
const count = (n, one) => `${n} ${one}`, sign = op => ({"<=": "\\u2264"})[op] || op;
const h = (tag, props, ...kids) => ({ tag, props: props || {}, kids: kids.flat(Infinity).filter(Boolean), dataset: {} });
const { project, views, at } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const state = { project, byId: new Map(project.items.map(i => [i.id, i])), rows: project.items.map(i => ({ items: [i], groupName: "Parts" })) };
const viewOf = id => views.find(v => v.id === id), byRoom = v => v, rowOfItem = id => id, go = () => {}, route = () => ({ id: at });
"""
SHOW = """
const boxes = {}, lines = [], heads = [];
const walk = n => {
  if (!n.tag) return;
  if (n.props["data-id"]) boxes[n.props["data-id"]] = { red: n.props.class.includes("bad"), says: n.props["aria-label"] };
  if (n.props["data-from"]) lines.push([n.props["data-from"], n.props["data-to"], n.props.class]);
  if (n.props.class === "col") heads.push(n.kids[0]);
  n.kids.forEach(walk);
};
build().forEach(walk);
console.log(JSON.stringify({ boxes, lines, heads }));
"""


def draw(project, at=""):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    code = "\n".join(x for x in MAP.read_text(encoding="utf-8").splitlines() if not x.startswith("import "))
    code = STAND_IN + code.replace("export default ", "") + SHOW
    data = json.dumps({"project": project.model_dump(), "views": evaluate_views(project), "at": at})
    done = subprocess.run([node, "-e", code], input=data, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.mark.parametrize("at", ["", "BUD-001"])
def test_limit_is_drawn_and_turns_red_only_when_it_breaks(at):
    project = load_sample("demo.json")
    seen = draw(project, at)
    assert seen["boxes"]["REQ-004"] == {"red": False, "says": "system response limit. \u2264 20 ms"}
    assert ["BUD-001", "REQ-004", ""] in seen["lines"] and seen["heads"][-1].startswith("Limit")
    project.what_if = [WhatIf(req_id="REQ-001", new_value="7", unit="ms")]
    seen = draw(project, at)
    assert seen["boxes"]["BUD-001"]["red"] and seen["boxes"]["REQ-004"]["red"]
    assert ["BUD-001", "REQ-004", "bad"] in seen["lines"]
    if not at:  # the other budget still holds
        assert not seen["boxes"]["BUD-002"]["red"] and not seen["boxes"]["REQ-007"]["red"]


def test_a_changed_limit_shows_its_new_size():
    project = load_sample("demo.json")
    project.what_if = [WhatIf(req_id="REQ-004", new_value="15", unit="ms")]
    assert draw(project, "BUD-001")["boxes"]["REQ-004"] == {"red": True, "says": "system response limit. \u2264 15 ms"}


def test_every_budget_in_the_big_sample_shows_its_limit():
    project = load_sample("drone.json")
    for budget in [b for b in project.budgets if b.confirmed][::6]:
        seen = draw(project, budget.id)
        assert budget.limit in seen["boxes"] and len(seen["boxes"]) <= 12 + 1 + 12
        assert all(a in seen["boxes"] and b in seen["boxes"] for a, b, _ in seen["lines"])
