import json

import pytest

from reqbreak.engine import evaluate
from reqbreak.project import (add_new_items, manual_item, next_number, open_text, replace_item, revise, save_text,
                              set_what_if)
from reqbreak.sample import load_sample
from reqbreak.schema import Project


def test_saved_project_reopens_the_same():
    project = load_sample()
    set_what_if(project, "REQ-001", "7", "milliseconds")
    again = open_text(save_text(project))
    assert again == project and evaluate(again) == evaluate(project)
    assert evaluate(again)[0].after.message == "over by 1 ms"


@pytest.mark.parametrize("data", ["", "hello", "[]", '{"schema_version": 2}', '{"items": [{"id": 1}]}',
                                  '{"what_if": [{"req_id": "REQ-9", "new_value": "1", "unit": "ms"}]}'])
def test_bad_project_files_are_refused(data):
    with pytest.raises(ValueError, match="project"):
        open_text(data)


def test_what_if_never_changes_the_saved_value():
    project = load_sample()
    set_what_if(project, "REQ-001", "7", "ms")
    set_what_if(project, "REQ-001", "9", "ms")
    assert len(project.what_if) == 1 and project.items[0].value == "5"


def test_manual_and_edited_items():
    project = Project()
    item = manual_item(project, " pump time ", "<=", "1,500", "milliseconds")
    assert (item.id, item.name, item.value, item.unit, item.status) == ("REQ-001", "pump time", "1500", "ms", "accepted")
    project.items = [item]
    replace_item(project, revise(item, "pump time", "==", "2", "s", "accepted"))
    now = project.items[0]
    assert (now.kind, now.value, now.unit, now.original_value) == ("value", "2", "s", "1,500")
    for bad in (("", "<=", "1", "ms"), ("x", "<=", "one", "ms"), ("x", "<=", "1", "users")):
        with pytest.raises(ValueError):
            manual_item(project, *bad)


def test_adding_the_same_pdf_twice_adds_nothing():
    project = load_sample()
    assert add_new_items(project, load_sample().items) == 0
    project.items = project.items[:3]
    assert add_new_items(project, load_sample().items) == 5
    assert next_number(project.items) == 9
