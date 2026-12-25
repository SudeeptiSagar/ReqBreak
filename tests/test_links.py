"""Links between requirements, how far a change travels, and ways to repair a budget."""
import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from reqbreak import links, types
from reqbreak.chain import chain
from reqbreak.engine import evaluate
from reqbreak.fixes import fixes
from reqbreak.report import project_report
from reqbreak.sample import load_sample
from reqbreak.schema import Budget, Link, Project, Requirement, Statement, WhatIf

ROOT = Path(__file__).resolve().parents[1]


def say(n, text, ref=None):
    return Statement(id=f"S-{n:04d}", doc="x.pdf", page=1, text=text, ref=ref)


def part(n, value, op="<=", unit="g", statement=None):
    return Requirement(id=f"REQ-{n:03d}", name=f"part {n}", kind="limit", op=op, value=str(value), unit=unit, source="manual",
                       original_value=str(value), original_unit=unit, status="accepted", statement=statement)


# ---------- finding links ----------
def test_links_the_authors_wrote():
    rows = [say(1, "SRS-1 The pump shall start on command.", "SRS-1"),
            say(2, "SRS-2 The valve shall open after the start in SRS-1.", "SRS-2"),
            say(3, "The gate shall close within the time given in SRS-9."),
            say(4, "SRS-4 The logger shall store every alarm message for ninety days.", "SRS-4"),
            say(5, "SRS-5 The logger shall store every alarm message for ninety days.", "SRS-5")]
    found = links.written(rows)
    assert [(x.a, x.b, x.kind, x.found_by) for x in found] == [
        ("S-0002", "S-0001", "depends", "reference"), ("S-0004", "S-0005", "duplicate", "wording")]
    assert all(x.status == "suggested" for x in found)  # a person still decides


def test_same_words_with_another_number_are_not_a_repeat():
    assert links.written([say(1, "The survey camera shall store pictures within 5 seconds after landing."),
                          say(2, "The survey camera shall store pictures within 9 seconds after landing.")]) == []


def test_no_pair_is_asked_twice_or_against_itself():
    rows = [say(n, f"The {w} shall send its {v} to the recorder.") for n, (w, v) in enumerate(
        (w, v) for w in ("pump", "valve", "motor", "sensor") for v in ("heat", "speed", "state"))]
    pairs = links.questions(rows, None)
    assert pairs and all(a != b for a, b in pairs)
    assert len({frozenset(p) for p in pairs}) == len(pairs)
    known = [Link(a=rows[pairs[0][0]].id, b=rows[pairs[0][1]].id, kind="depends")]
    assert set(pairs[0]) not in [set(p) for p in links.questions(rows, None, known)]


def answers(letter, sure=.9):
    return lambda *_: {**dict.fromkeys("ABCDE", 0.0), letter: sure, "E": 1 - sure}


def test_the_model_must_be_sure_and_must_have_proof():
    one, two = say(1, "The horn shall sound when the parachute opens."), say(2, "The parachute shall open below 5 m/s.")

    def run(rate, quote, source=False):
        return links.judge([(one, two)], "m", rate=rate, first_is_source=lambda *_: source, prove=lambda a, b, m: links.prove(a, b, m, chat=lambda *_: [quote]))
    (link, sure), = run(answers("A"), "when the parachute opens")
    assert (link.a, link.b, link.quote) == ("S-0001", "S-0002", "when the parachute opens") and sure == pytest.approx(.9)
    (link, _), = run(answers("A"), "when the parachute opens", source=True)
    assert (link.a, link.b) == ("S-0002", "S-0001")  # the first is the source, so the second needs it
    assert run(answers("A", .05), "when the parachute opens") == []  # not sure
    assert run(answers("A"), "when the balloon opens") == []  # words that are not in the text
    three = say(3, "The recorder shall store the temperature.")
    assert links.judge([(one, three)], "m", rate=answers("C"), prove=lambda *_: "the horn") == []  # they cannot clash


def test_direction_does_not_come_from_the_order(monkeypatch):
    one, two = say(1, "The horn shall sound when the parachute opens."), say(2, "The parachute shall open below 5 m/s.")

    def lazy(system, letters, a, b, model):  # always leans to the first, a little more when it is the real source
        return {"A": .99 if a is two else .9}
    monkeypatch.setattr(links, "_letter", lazy)
    assert links.first_is_source(two, one, "m") and not links.first_is_source(one, two, "m")


# ---------- how far a change travels ----------
def test_a_change_climbs_from_budget_to_budget():
    p = Project(items=[part(1, 5), part(2, 5), part(3, 10), part(4, 4), part(5, 14), part(6, 3), part(7, 100)],
                budgets=[Budget(id="BUD-001", name="arm", terms=["REQ-001", "REQ-002"], limit="REQ-003", confirmed=True),
                         Budget(id="BUD-002", name="drone", terms=["REQ-003", "REQ-004"], limit="REQ-005", confirmed=True),
                         Budget(id="BUD-003", name="other", terms=["REQ-006"], limit="REQ-007", confirmed=True)],
                what_if=[WhatIf(req_id="REQ-001", new_value="7", unit="g")])
    found = chain(p)
    assert [(b["budget"], b["step"], b["broken"], b["needs"]) for b in found["budgets"]] == [
        ("BUD-001", 1, True, "12 g"), ("BUD-002", 2, True, "16 g")]
    assert found["moved"] == ["REQ-003"]
    p.what_if = [WhatIf(req_id="REQ-001", new_value="4", unit="g")]
    assert [b["budget"] for b in chain(p)["budgets"]] == ["BUD-001"]  # it still fits, so it stops there


def test_only_accepted_links_carry_a_change():
    rows = [say(n, f"Part {n} shall work.") for n in range(1, 6)]
    p = Project(statements=rows, items=[part(1, 5, statement="S-0001")], what_if=[WhatIf(req_id="REQ-001", new_value="7", unit="g")],
                links=[Link(a="S-0002", b="S-0001", kind="depends", status="accepted"),
                       Link(a="S-0003", b="S-0002", kind="depends", status="accepted"),
                       Link(a="S-0004", b="S-0001", kind="depends"),
                       Link(a="S-0001", b="S-0005", kind="depends", status="accepted"),
                       Link(a="S-0003", b="S-0001", kind="conflict", status="rejected")])
    assert [(t["id"], t["step"]) for t in chain(p)["texts"]] == [("S-0002", 1), ("S-0003", 2)]
    assert [t["id"] for t in chain(p, ["S-0002"])["texts"]][0] == "S-0003"
    text = project_report(p)
    assert "## Requirements to check again (2)" in text and "## Links between requirements (3)" in text


def test_a_circle_of_links_ends():
    rows = [say(n, f"Part {n} shall work.") for n in range(1, 4)]
    p = Project(statements=rows, links=[Link(a=f"S-000{a}", b=f"S-000{b}", kind="depends", status="accepted") for a, b in ((1, 2), (2, 3), (3, 1))])
    assert len(chain(p, ["S-0001"])["texts"]) == 2


# ---------- repairs ----------
def test_every_repair_holds():
    rng, tried = random.Random(7), 0
    for _ in range(250):
        n, op = rng.randint(1, 6), rng.choice(["<=", "<", ">=", ">"])
        items = [part(k, round(rng.uniform(.5, 90), rng.randint(0, 3)), "<=" if op[0] == "<" else ">=", rng.choice(["g", "kg"] if rng.random() < .3 else ["g"])) for k in range(1, n + 1)]
        total = sum(float(i.value) * (1000 if i.unit == "kg" else 1) for i in items)
        limit = round(total * (rng.uniform(.4, .999) if op[0] == "<" else rng.uniform(1.001, 1.8)), rng.randint(0, 2)) or 1
        p = Project(items=[*items, part(90, limit, op)], budgets=[Budget(id="BUD-001", name="b", terms=[i.id for i in items], limit="REQ-090", confirmed=True)])
        if evaluate(p)[0].after.status != "break":
            assert fixes(p, "BUD-001") == []
            continue
        tried += 1
        ways = fixes(p, "BUD-001")
        assert ways
        for way in ways:
            p.what_if = [WhatIf(req_id=c["req_id"], new_value=c["new_value"], unit=c["unit"]) for c in way["changes"]]
            assert evaluate(p)[0].after.status == "ok", (op, limit, way)
        p.what_if = []
        kept = fixes(p, "BUD-001", ["REQ-001", "REQ-090"])
        assert not {"REQ-001", "REQ-090"} & {c["req_id"] for w in kept for c in w["changes"]}
    assert tried > 200


def test_a_repair_says_what_else_it_breaks():
    p = load_sample("drone.json")
    broken = next(b.id for b, c in zip(p.budgets, evaluate(p)) if c.after.status == "break")
    ways = fixes(p, broken)
    assert ways[0]["also"] == [] and {w["kind"] for w in ways} >= {"one", "limit"}
    with pytest.raises(ValueError):
        fixes(p, "BUD-999")


# ---------- requirement types ----------
def test_types():
    assert types.type_of("The system shall respond to every search within 3 seconds.") == "performance"
    assert types.type_of("Only authorized users shall be able to access the customer database with a password.") == "security"
    assert types.type_of("Qwx zzv.") is None  # it says nothing when it does not know
    assert set(types.NAMES) == set(Statement.model_fields["type"].annotation.__args__[0].__args__)


# ---------- the browser's own code ----------
def node(script, module, data):
    if not shutil.which("node"):
        pytest.skip("Node is not installed")
    done = subprocess.run([shutil.which("node"), "--input-type=module", "-e", script, (ROOT / "frontend/lib" / module).as_uri()],
                          input=json.dumps(data), capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_sentence_is_found_on_its_page():
    script = """const { place } = await import(process.argv[1]); const rows = JSON.parse((await import("node:fs")).readFileSync(0, "utf8"));
    console.log(JSON.stringify(rows.map(([page, text]) => { const at = place(page, text); return at && page.slice(at[0], at[0] + at[1]); })));"""
    page = "Title\r\nAIR-1 The front arm shall weigh\r\nno more than 118 g.\r\nAIR-2 The rear arm shall be re\ufffeplaced. Page 4\r\n in the field by one person only."
    assert node(script, "find-text.mjs", [
        [page, "The front arm shall weigh no more than 118 g."], [page, "AIR-2 The rear arm shall be re-placed."],
        [page, "The rear arm shall be replaced. in the field by one person only."], [page, "The pump shall start at once."]]) == [
        "The front arm shall weigh\r\nno more than 118 g", "AIR-2 The rear arm shall be re\ufffeplaced",
        "The rear arm shall be re\ufffeplaced. Page 4\r\n in the field by one person only", None]


def test_map_of_linked_requirements():
    script = """const { mapModel } = await import(process.argv[1]); const [project, at] = JSON.parse((await import("node:fs")).readFileSync(0, "utf8"));
    const rows = project.statements.map(s => ({ id: s.id, ref: s.ref || s.id, text: s.text, items: [], groupName: "x", statement: s }));
    const m = mapModel({ project, byId: new Map(), rows, rowById: new Map(rows.map(r => [r.id, r])) }, [], at, v => v, id => id);
    console.log(JSON.stringify(m && { boxes: m.boxes.map(b => [b.id, b.col]), lines: m.lines.map(l => [l.from, l.to]) }));"""
    p = Project(statements=[say(n, f"Part {n} shall work.") for n in range(1, 5)],
                links=[Link(a="S-0002", b="S-0001", kind="depends", status="accepted"), Link(a="S-0003", b="S-0002", kind="depends", status="accepted"),
                       Link(a="S-0004", b="S-0001", kind="depends")]).model_dump()
    whole = node(script, "map-model.mjs", [p, "links"])
    assert whole == {"boxes": [["S-0001", 0], ["S-0002", 1], ["S-0003", 2]], "lines": [["S-0001", "S-0002"], ["S-0002", "S-0003"]]}
    twins = {**p, "links": [{**p["links"][0], "kind": "duplicate"}]}  # only a repeat: still something to draw
    assert node(script, "map-model.mjs", [twins, "links"]) == {"boxes": [["S-0002", 0], ["S-0001", 2]], "lines": [["S-0002", "S-0001"]]}
    assert node(script, "map-model.mjs", [p, "S-0002"])["boxes"] == [["S-0001", 0], ["S-0002", 1], ["S-0003", 2]]
