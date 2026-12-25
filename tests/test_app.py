"""Drives the real screen through the PRD flow, without a browser or a model."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from reqbreak.sample import load_sample

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def app():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    return at


def press(at, text, n=0):
    at = [b for b in at.button if b.label == text][n].click().run()
    assert not at.exception
    return at


def box(at, text, n=0, kind="text_input"):
    return [w for w in getattr(at, kind) if w.label == text][n]


def errors(at):
    return " ".join(e.value for e in at.error)


def add(at, name, op, value, unit):
    box(at, "Name").input(name)
    box(at, "Rule", kind="selectbox").select(op)
    box(at, "Value").input(value)
    box(at, "Unit").input(unit)
    return press(at, "Add requirement")


def test_sample_what_if_breaks_and_undo_restores(app):
    at = press(app, "Load sample")
    box(at, "New value").input("7")
    at = press(at, "See what breaks")
    assert "breaks 1 of 2 budgets" in errors(at) and "over by 1 ms" in errors(at)
    assert any("7 ms + 8 ms + 6 ms = 21 ms; limit <= 20 ms" == c.value for c in at.code)
    assert at.session_state.project.items[0].value == "5"
    at = press(at, "Undo")
    assert at.session_state.project == load_sample() and not at.error


def test_by_hand_from_nothing_to_a_broken_budget(app):
    at = app
    for row in [("sensor", "<=", "5", "ms"), ("processing", "<=", "0.008", "s"), ("actuator", "==", "6", "msec"),
                ("response", "<", "20", "ms")]:
        at = add(at, *row)
    # Boxes are empty again after each add.
    assert box(at, "Value").value == ""
    names = [w for w in at.text_input if w.key.startswith("new-")]
    names[0].input("end to end")
    [w for w in at.multiselect if w.key.startswith("new-")][0].set_value(["REQ-001", "REQ-002", "REQ-003"])
    [w for w in at.selectbox if w.key.startswith("new-")][0].select("REQ-004")
    at = press(at, "Add budget")
    assert not at.session_state.project.budgets[0].confirmed and not at.code
    at = press(at, "Confirm")
    assert at.session_state.project.budgets[0].confirmed
    box(at, "New value").input("6")
    at = press(at, "See what breaks")
    assert "exactly that" in errors(at)  # 20 ms breaks "< 20 ms"


def test_typing_mistakes_show_a_message_and_add_nothing(app):
    at = add(app, "sensor", "<=", "five", "ms")
    assert "not a number" in errors(at) and not at.session_state.project.items
    assert box(at, "Name").value == "sensor"  # nothing to type again


def test_changing_a_budget_needs_confirming_again(app):
    at = press(app, "Load sample")
    parts = [w for w in at.multiselect if w.key.startswith("terms-")][0]
    parts.set_value(["REQ-001", "REQ-002"])
    at = press(at, "Save changes")
    assert [b.confirmed for b in at.session_state.project.budgets] == [False, True]
    at = press(at, "Confirm")
    assert "7 ms to spare" in " ".join(s.value for s in at.success)


def test_rejecting_a_part_makes_the_budget_incomplete(app):
    at = press(press(app, "Load sample"), "Reject")
    assert at.session_state.project.items[0].status == "rejected"
    assert any("not accepted" in i.value for i in at.info)


def test_what_if_refuses_wrong_unit(app):
    at = press(app, "Load sample")
    box(at, "New value").input("7")
    [w for w in at.text_input if w.key.startswith("unit-")][0].input("W")
    at = press(at, "See what breaks")
    assert "cannot change to W" in errors(at) and not at.session_state.project.what_if


def test_suggestions_are_reviewed_before_use(app):
    project = load_sample()
    for item in project.items:
        item.status = "suggested"
    app.session_state.project = project
    at = app.run()
    assert not at.exception and "not accepted" in " ".join(i.value for i in at.info)
    for _ in project.items:
        at = press(at, "Accept")
    assert all(i.status == "accepted" for i in at.session_state.project.items)
    assert len([c for c in at.code]) >= 2


def test_text_from_a_pdf_is_not_read_as_markdown(app):
    project = load_sample()
    project.items[0].quote = "Cost is $5 and $6 *now* [x](http://evil.example) <b>"
    app.session_state.project = project
    at = app.run()
    shown = next(m.value for m in at.markdown if m.value.startswith("“Cost"))
    assert r"\$5" in shown and r"\*now\*" in shown and r"\[x\]" in shown


def test_page_moves_nothing_when_a_message_goes_away(app):
    # A message above the tabs used to vanish mid-click and send people back to the first tab.
    at = press(app, "Load sample")
    assert len(at.toast) == 1 and not at.success[0].value.startswith("Sample")


def test_open_project_survives_a_code_reload(app):
    class OldProject:  # stands in for the class from before the edit
        def model_dump_json(self):
            return load_sample().model_dump_json()

    app.session_state.project = OldProject()
    at = press(app.run(), "Reject")
    assert at.session_state.project.items[0].status == "rejected"
