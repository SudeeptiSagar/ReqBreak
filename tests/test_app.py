"""Drives the real app screens, with every connection beyond this computer blocked."""
import socket
from types import SimpleNamespace

import pytest
import requests
import streamlit as st
from streamlit.testing.v1 import AppTest

from reqbreak.extract import pdf
from reqbreak.project import open_text, save_text
from reqbreak.report import project_report
from reqbreak.sample import load_sample


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    real = socket.socket.connect

    def local_only(self, address):
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1", "localhost"):
            raise AssertionError(f"tried to reach {address}")
        return real(self, address)
    monkeypatch.setattr(socket.socket, "connect", local_only)


def one(rows, label, n=0):
    return [r for r in rows if r.label == label][n]


def click(app, label, n=0):
    one(app.button, label, n).click().run()
    assert not app.exception, app.exception
    return app


@pytest.fixture
def app():
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not at.exception, at.exception
    return at


def try_change(app, value, unit="ms"):
    one(app.text_input, "New number").input(value).run()
    app.text_input(key=next(x.key for x in app.text_input if (x.key or "").startswith("unit-"))).input(unit).run()
    return click(app, "Try it")


def test_sample_what_if_breaks_and_undo_restores(app):
    click(app, "Load sample")
    assert not app.error
    try_change(app, "7")
    assert "over by 1 ms" in app.error[0].value
    project = app.session_state.project
    assert "over by 1 ms" in project_report(project) and project.items[0].value == "5"
    assert open_text(save_text(project)) == project
    click(app, "Undo")
    assert not app.error and not app.session_state.project.what_if


def test_wrong_units_and_numbers_are_explained(app):
    click(app, "Load sample")
    try_change(app, "7", "W")
    assert any("cannot be compared" in w.value for w in app.warning)
    try_change(app, "seven")
    assert any("not a number" in e.value for e in app.error)


def test_by_hand_from_nothing_to_a_checked_budget(app):
    names = [n for n, x in enumerate(app.text_input) if x.label == "Name"]
    for name, value in (("pump", "3"), ("valve", "1"), ("total limit", "4")):
        app.text_input[names[0]].input(name)
        one(app.text_input, "Number").input(value)
        one(app.text_input, "Unit").input("s")
        click(app, "Add item")
    assert [i.status for i in app.session_state.project.items] == ["accepted"] * 3
    budget_name = next(x for x in app.text_input if x.placeholder == "end-to-end response")
    budget_name.input("total time")
    one(app.multiselect, "Parts to add up").set_value(["REQ-001", "REQ-002"])
    one(app.selectbox, "Limit").set_value("REQ-003")
    click(app, "Create budget")
    assert not app.metric  # nothing is calculated before a person confirms
    click(app, "Confirm budget")
    assert app.metric[0].value == "4 s" and any("0 s to spare" in x.value for x in app.success)


def test_review_decides_what_counts(app):
    click(app, "Load sample")
    project = app.session_state.project
    project.items = [i.model_copy(update={"status": "suggested"}) for i in project.items]
    app.run()
    assert not app.metric and any("not accepted" in x.value for x in app.info)
    click(app, "Accept")
    click(app, "Reject")
    assert [i.status for i in app.session_state.project.items][:3] == ["accepted", "rejected", "suggested"]


def test_editing_a_budget_asks_for_confirmation_again(app):
    click(app, "Load sample")
    one(app.multiselect, "Parts").set_value(["REQ-001"]).run()
    click(app, "Save changes")
    assert not app.session_state.project.budgets[0].confirmed
    click(app, "Confirm budget")
    assert app.session_state.project.budgets[0].confirmed


def test_stopped_model_gives_a_clear_message(monkeypatch):
    monkeypatch.setattr(pdf, "model_ready", lambda: False)
    with pytest.raises(pdf.ExtractionError, match="Ollama is not running"):
        pdf.suggest_from_pdf("samples/demo.pdf")


def test_unsaved_work_is_not_replaced_by_accident(app):
    click(app, "Load sample")
    assert not app.checkbox
    try_change(app, "7")
    assert any("unsaved" in w.value for w in app.warning) and one(app.button, "Load sample").disabled
    one(app.checkbox, "Replace my unsaved work").check().run()
    click(app, "Load sample")
    assert not app.session_state.project.what_if and not app.checkbox


def test_open_project_survives_a_code_edit(app):
    class OldProject:  # stands in for the class from before the edit
        def model_dump_json(self):
            return save_text(load_sample())

    app.session_state.project = OldProject()
    app.run()
    one(app.multiselect, "Parts").set_value(["REQ-001"]).run()
    click(app, "Save changes")
    assert app.session_state.project.budgets[0].terms == ["REQ-001"]


@pytest.mark.parametrize("reply,model,message", [
    ({"models": [{"name": "qwen3:4b"}]}, "qwen3:4b", None),
    ({"models": []}, "qwen3:8b", "not downloaded"), (None, "qwen3:8b", "not running")])
def test_picks_a_model_that_is_installed(monkeypatch, reply, model, message):
    def get(*args, **kwargs):
        if reply is None:
            raise requests.ConnectionError
        return SimpleNamespace(json=lambda: reply)
    monkeypatch.setattr(requests, "get", get)
    st.cache_data.clear()
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    st.cache_data.clear()
    assert one(at.selectbox, "Local model").value == model
    assert [message in w.value for w in at.warning] == ([True] if message else [])
