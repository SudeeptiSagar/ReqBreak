"""The 551-requirement sample has known answers: samples/make_large.py planted them."""
import sys
from pathlib import Path

import pytest

from reqbreak.analysis import analyse, evaluate_views
from reqbreak.compare import compare
from reqbreak.extract.document import group_statements, read_document
from reqbreak.groups import by_meaning, by_section
from reqbreak.project import open_text, save_text, set_what_if
from reqbreak.report import project_report
from reqbreak.sample import SAMPLES, load_sample
from reqbreak.schema import Project

sys.path.insert(0, str(SAMPLES))
from make_large import specification  # noqa: E402


@pytest.fixture(scope="module")
def drone():
    return load_sample("drone.json")


@pytest.fixture(scope="module")
def planted():
    return [r for _, rows in specification() for r in rows]


def test_every_requirement_is_read_with_the_right_text(planted):
    statements, items, sections, titles = read_document((SAMPLES / "drone.pdf").read_bytes(), "drone.pdf")
    read = {s.ref: s.text for s in statements}
    assert len(statements) == len(planted) == 551
    assert all(r["text"] in read[r["id"]] for r in planted)
    groups = group_statements(statements, sections, titles)
    assert len(groups) == 15 and groups[1].name == "2 Airframe"
    ids = {s.id for s in statements}
    assert len(items) == 215 and all(i.statement in ids for i in items)


def test_flags_are_exactly_the_planted_ones(drone, planted):
    flags = analyse(drone)["flags"]
    got = {s.ref: {f["kind"] for f in flags[s.id]} for s in drone.statements if s.id in flags}
    want = {r["id"]: r["flag"] for r in planted if r["flag"]}
    assert got.keys() == want.keys() and all(want[k] in got[k] for k in want)


def test_finds_the_one_broken_budget_and_the_one_conflict(drone):
    result = analyse(drone)
    assert [(b["id"], b["message"]) for b in result["budgets"] if b["status"] == "break"] == [("BUD-019", "over by 8 g")]
    assert len(result["conflicts"]) == 1


def test_a_dismissed_flag_stays_away(drone):
    project = drone.model_copy(deep=True)
    flags = analyse(project)["flags"]
    statement = next(s for s in project.statements if s.id in flags)
    flag = flags[statement.id][0]
    statement.ignored.append(f"{flag['kind']}:{flag['words'].lower()}")
    assert statement.id not in analyse(open_text(save_text(project)))["flags"]


def test_how_far_a_part_can_go_is_exactly_the_limit():
    project = load_sample()
    sensor = next(p for p in evaluate_views(project)[0]["parts"] if p["id"] == "REQ-001")
    assert sensor["reach"] == "6 ms"  # 6 + 8 + 6 = 20, the limit
    set_what_if(project, "REQ-001", "6", "ms")
    assert evaluate_views(project)[0]["status"] == "ok"
    set_what_if(project, "REQ-001", "6.001", "ms")
    assert evaluate_views(project)[0]["status"] == "break"


def test_a_part_too_small_to_fix_a_break_says_so(drone):
    project = drone.model_copy(deep=True)
    view = next(b for b in evaluate_views(project) if b["status"] == "break")
    set_what_if(project, max(view["parts"], key=lambda p: p["number"])["id"], "99999", "g")
    view = next(b for b in evaluate_views(project) if b["id"] == view["id"])
    assert any(p["reach"] is None for p in view["parts"])


def test_compare_finds_only_what_changed(drone):
    statements, items, _, _ = read_document((SAMPLES / "drone_v2.pdf").read_bytes(), "drone_v2.pdf")
    before = drone.model_copy(deep=True)
    found = compare(drone, statements, items, "drone.pdf")
    assert drone == before  # comparing never changes the project
    assert {(n["name"], tuple(n["after"])) for n in found["numbers"]} == {
        ("flight computer response time", ("<=", "14", "ms")), ("camera gimbal power", ("<=", "9.5", "W"))}
    assert (len(found["reworded"]), len(found["added"]), len(found["removed"])) == (11, 14, 3)
    assert {(b["id"], b["message"]) for b in found["budgets"] if b["newly_broken"]} == {
        ("BUD-012", "over by 6 ms"), ("BUD-020", "over by 1.8 W")}


def test_comparing_a_document_with_itself_finds_nothing(drone):
    statements, items, _, _ = read_document((SAMPLES / "drone.pdf").read_bytes(), "again.pdf")
    found = compare(drone, statements, items, "drone.pdf")
    assert not any(found[k] for k in ("numbers", "reworded", "added", "removed")) and found["same"] == 551


def test_report_lists_conflicts_and_unclear_wording(drone):
    text = project_report(drone)
    assert "## Possible conflicts" in text and "## Unclear wording (84)" in text and "over by 8 g" in text


def test_projects_saved_before_this_version_still_open():
    old = Path(SAMPLES / "demo.json").read_text(encoding="utf-8")
    assert '"statements"' not in old
    project = open_text(old)
    assert project.statements == [] and analyse(project)["budgets"][0]["status"] == "ok"


def test_groups_never_exceed_the_limit():
    topics = ["battery charge cell voltage", "camera image lens zoom", "radio antenna signal channel"]
    texts = [f"The {topics[n % 3]} part {n} shall pass its check." for n in range(900)]
    names = by_meaning(texts)
    assert len(names) == 900 and 1 < len(set(names)) <= 18
    assert len({names[0], names[1], names[2]}) == 3
    assert by_section([(None, None)] * 50) is None


def test_reading_can_be_stopped():
    assert read_document((SAMPLES / "drone.pdf").read_bytes(), "x", cancelled=lambda: True)[0] == []


def test_document_numbers_and_phrases_are_not_values(monkeypatch):
    from reqbreak.extract import document
    monkeypatch.setattr(document, "_pages", lambda *a: [
        "Hand-off System Interface Document, TCS 208 g.\nPhase 1 will be a 24 month period of work on the station."])
    statements, items, _, _ = read_document(b"", "x")
    assert [i.unit for i in items] == ["month"] and statements[-1].ref is None


def test_empty_project():
    assert analyse(Project()) == {"budgets": [], "flags": {}, "conflicts": [], "ideas": [],
                                  "chain": {"budgets": [], "moved": [], "texts": []}, "types": {}, "adds_up": False}


def test_says_when_a_document_has_nothing_to_add_up():
    """Before anything is accepted, too: the drone can give budgets, a list of features cannot."""
    from reqbreak.extract.document import read_pages
    statements, items, _, _ = read_document((SAMPLES / "drone.pdf").read_bytes(), "drone.pdf")
    assert all(i.status == "suggested" for i in items) and analyse(Project(statements=statements, items=items))["adds_up"]
    statements, items, _, _ = read_pages(["The system shall offer at least 5 TB of storage.\n\nReports shall cover the last 2 years."], "erp.pdf")
    assert len(items) == 2 and not analyse(Project(statements=statements, items=items))["adds_up"]
