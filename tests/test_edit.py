import pytest

from reqbreak import edit
from reqbreak.engine import evaluate
from reqbreak.extract.normalize import standard_unit
from reqbreak.graph import to_dot
from reqbreak.sample import load_sample
from reqbreak.schema import Project


def test_manual_item_is_accepted_and_keeps_what_was_typed():
    item = edit.manual_item(Project(), " sensor  latency ", "<=", "1,000", "milliseconds")
    assert (item.id, item.name, item.value, item.unit) == ("REQ-001", "sensor latency", "1000", "ms")
    assert (item.original_value, item.original_unit) == ("1,000", "milliseconds")
    assert (item.kind, item.source, item.status) == ("limit", "manual", "accepted")


@pytest.mark.parametrize("name,value,unit,word", [
    ("", "5", "ms", "name"), ("a", "", "ms", "number"), ("a", "five", "ms", "not a number"),
    ("a", "nan", "ms", "not a number"), ("a", "5", "", "unit"), ("a", "5", "users", "not a unit")])
def test_bad_typing_gives_a_clear_message(name, value, unit, word):
    with pytest.raises(ValueError, match=word) as error:
        edit.manual_item(Project(), name, "<=", value, unit)
    assert "validation error" not in str(error.value)


def test_edit_keeps_the_original_and_quote():
    old = load_sample().items[0]
    new = edit.changed_item(old, "sensor", "==", "0.007", "seconds", "accepted")
    assert (new.value, new.unit, new.kind, new.op) == ("0.007", "s", "value", "==")
    assert (new.original_value, new.original_unit, new.quote) == ("5", "ms", old.quote)
    assert old.value == "5"


@pytest.mark.parametrize("written", ["ms", "\u00b5s", "\u00b0C", "\u00b0F", "%", "deg", "rpm", "kB", "Mbit/s", "MB/s", "h",
                                     "year", "month", "dBm", "dpi", "V", "m/s", "min/d", "TB/d", "in", "Hz"])
def test_a_saved_unit_can_be_typed_again(written):
    assert standard_unit(written) == written


def test_reading_the_same_pdf_twice_adds_nothing_even_after_an_edit():
    project = load_sample()
    again = [i.model_copy(update={"status": "suggested"}) for i in project.items]
    project.items = [edit.changed_item(project.items[0], "x", "<=", "9", "ms", "accepted"), *project.items[1:]]
    assert edit.new_only(project, again) == []
    # The same number twice in one sentence is two requirements.
    twin = [again[0], again[0]]
    assert [i.id for i in edit.new_only(Project(), twin)] == ["REQ-001", "REQ-002"]


def test_what_if_refuses_another_kind_of_unit():
    item = load_sample().items[0]
    assert edit.what_if(item, "0.007", "s").unit == "s"
    with pytest.raises(ValueError, match="cannot change"):
        edit.what_if(item, "7", "W")


def test_saved_project_reopens_the_same():
    project = load_sample()
    project.what_if = [edit.what_if(project.items[0], "7", "ms")]
    again = edit.open_project(project.model_dump_json(indent=2).encode())
    assert again == project and evaluate(again) == evaluate(project)


@pytest.mark.parametrize("data", [b"", b"{", b"\xff\xfe", b'{"schema_version": 2}', b'{"items": [{}]}',
                                  b'{"what_if": [{"req_id": "REQ-9", "new_value": "1", "unit": "ms"}]}'])
def test_bad_project_file_is_refused(data):
    with pytest.raises(ValueError, match="This"):
        edit.open_project(data)


def _line(dot, start):
    return next(line for line in dot.splitlines() if line.startswith(start))


def test_graph_turns_only_the_broken_budget_and_limit_red():
    project = load_sample()
    assert "BREAKS" not in to_dot(project)
    project.what_if = [edit.what_if(project.items[0], "7", "ms")]
    dot = to_dot(project)
    red = "#fecaca"
    assert red in _line(dot, '"BUD-001" [') and red in _line(dot, '"REQ-004" [')
    assert red not in _line(dot, '"BUD-002" [') and red not in _line(dot, '"REQ-007" [')
    assert "over by 1 ms" in dot and "<= 5 ms \u2192 7 ms" in _line(dot, '"REQ-001" [')
    assert '"REQ-001" -> "BUD-001"' in dot and '"BUD-001" -> "REQ-004"' in dot


def test_graph_skips_unconfirmed_budgets_and_escapes_names():
    project = load_sample()
    project.items[0].name = 'a "b" \\ c'
    assert r'a \"b\" \\ c' in to_dot(project)
    for budget in project.budgets:
        budget.confirmed = False
    assert to_dot(project) == ""
