import pytest
from pydantic import ValidationError

from reqbreak.schema import Project, Requirement, WhatIf

ITEM = dict(id="REQ-001", name="sensor latency", kind="limit", op="<=", value="5", unit="ms", source="pdf",
            doc="demo.pdf", page=3, quote="The sensor shall respond within 5 ms.",
            original_value="5", original_unit="ms")


def test_prd_example_round_trips():
    project = Project(items=[ITEM], what_if=[{"req_id": "REQ-001", "new_value": "7", "unit": "ms"}])
    assert Project.model_validate_json(project.model_dump_json()) == project
    assert project.items[0].status == "suggested"


@pytest.mark.parametrize("change", [
    {"value": 5.1}, {"value": "abc"}, {"value": "NaN"}, {"value": "Infinity"},
    {"kind": "value"}, {"op": "=="}, {"quote": None}, {"page": 0}, {"extra": 1},
])
def test_bad_items_are_refused(change):
    with pytest.raises(ValidationError):
        Requirement(**{**ITEM, **change})


def test_manual_item_needs_no_quote():
    Requirement(**{**ITEM, "source": "manual", "doc": None, "page": None, "quote": None})


def test_number_text_is_kept_exactly():
    assert WhatIf(req_id="x", new_value="1,000.10", unit="ms").new_value == "1000.10"


def test_duplicate_ids_are_refused():
    with pytest.raises(ValidationError):
        Project(items=[ITEM, ITEM])


def test_original_number_stays_as_written():
    item = Requirement(**{**ITEM, "value": "1,000", "original_value": "1,000"})
    assert (item.value, item.original_value) == ("1000", "1,000")
