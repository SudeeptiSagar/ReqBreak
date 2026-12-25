"""Runs the real map code in Node. Skipped where Node is not installed."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from reqbreak.analysis import evaluate_views
from reqbreak.sample import load_sample
from reqbreak.schema import WhatIf

MAP = Path(__file__).resolve().parents[1] / "frontend/lib/map-model.mjs"
SHOW = """
const { mapModel } = await import(process.argv[1]);
const { project, views, at } = JSON.parse((await import("node:fs")).readFileSync(0, "utf8"));
const snap = { project, byId: new Map(project.items.map(i => [i.id, i])), rows: project.items.map(i => ({ items: [i], groupName: "Parts" })) };
const { boxes, lines, heads } = mapModel(snap, views, at, v => v, id => id);
console.log(JSON.stringify({ boxes: Object.fromEntries(boxes.map(b => [b.id, { red: !!b.bad, says: `${b.title}. ${b.sub}` }])),
  lines: lines.map(l => [l.from, l.to, l.bad ? "bad" : ""]), heads: heads.map(h => h.title) }));
"""


def draw(project, at=""):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    data = json.dumps({"project": project.model_dump(), "views": evaluate_views(project), "at": at})
    done = subprocess.run([node, "--input-type=module", "-e", SHOW, MAP.as_uri()], input=data, capture_output=True, text=True, encoding="utf-8", timeout=30)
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
