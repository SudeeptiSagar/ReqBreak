from datetime import datetime

import pytest

from reqbreak.extract import pdf
from reqbreak.extract.score import merge_labels, parse_label, score
from reqbreak.report import ResultRow, markdown_report, project_report
from reqbreak.sample import load_sample
from reqbreak.schema import Project

PAGE = "Overview.\n\nThe sensor shall respond within 5 ms and processing shall take 1,000 microseconds. Done."


def fake_pdf(monkeypatch, answer, page=PAGE):
    monkeypatch.setattr(pdf, "page_texts", lambda source: ["", page])
    monkeypatch.setattr(pdf, "model_ready", lambda: True)
    monkeypatch.setattr("reqbreak.extract.run.suggest", lambda *a: answer)


def test_one_sentence_with_two_values_gives_two_items(monkeypatch):
    fake_pdf(monkeypatch, [
        {"quote": "respond within 5 ms", "name": "sensor", "op": "<=", "value": "5", "unit": "ms"},
        {"quote": "take 1,000 microseconds", "name": "processing", "op": "==", "value": "1,000",
         "unit": "microseconds"},
        {"quote": "respond within 9 ms", "name": "invented", "op": "<=", "value": "9", "unit": "ms"}])
    items, log = pdf.suggest_from_pdf(b"x", "spec.pdf", first_id=4)
    assert [(i.id, i.page, i.value, i.status) for i in items] == [
        ("REQ-004", 2, "5", "suggested"), ("REQ-005", 2, "1000", "suggested")]
    assert items[0].quote.startswith("The sensor shall respond") and items[0].quote.endswith("microseconds.")
    assert items[1].original_value == "1,000" and [x["why"] for x in log] == ["quote not on page"]


def test_clear_errors(monkeypatch):
    with pytest.raises(pdf.ExtractionError, match="Cannot open"):
        pdf.suggest_from_pdf(b"not a pdf", "bad.pdf")
    fake_pdf(monkeypatch, [], page=" ")
    with pytest.raises(pdf.ExtractionError, match="no selectable text"):
        pdf.suggest_from_pdf(b"x")
    fake_pdf(monkeypatch, [])
    monkeypatch.setattr(pdf, "model_ready", lambda: False)
    with pytest.raises(pdf.ExtractionError, match="Ollama"):
        pdf.suggest_from_pdf(b"x")


def test_scoring():
    results = [{"position": 1, "seconds": 1, "items": [{"op": "<=", "value": "5.0", "unit": "ms"},
                                                       {"op": "==", "value": "2", "unit": "h*s", "original_unit": "hour(s)"},
                                                       {"op": "==", "value": "7", "unit": "\u00b5nit", "original_unit": "units"}]},
               {"position": 3, "seconds": 3, "items": []}]
    labels = merge_labels({"1": ["<= 9 ms"], "3": ["> 1 kg"]}, {"1": ["<= 5 milliseconds"]})
    out = score(labels, results, range(1, 101, 2))
    assert (out["candidates"], out["precision"], out["recall_on_filtered_candidates"]) == (2, 0.5, 0.5)
    with pytest.raises(ValueError):
        parse_label("5 ms")


def project():
    def item(n, name, value, **more):
        return dict(id=f"REQ-00{n}", name=name, kind="limit", op="<=", value=value, unit="ms", source="manual",
                    original_value=value, original_unit="ms", status="accepted", **more)
    return Project(items=[item(1, "sensor", "5"), item(2, "a|b <x>", "20")],
                   budgets=[dict(id="BUD-001", name="response", terms=["REQ-001"], limit="REQ-002", confirmed=True)],
                   what_if=[dict(req_id="REQ-001", new_value="21", unit="ms")])


def test_report_shows_engine_text_and_escapes():
    text = markdown_report(project(), [ResultRow("BUD-001", "ok", "5 ms", "20 ms", "15 ms")],
                           [ResultRow("BUD-001", "break", "21 ms", "20 ms", "-1 ms", "over by 1 ms")],
                           now=datetime(2026, 12, 25, 9))
    assert "| response | BREAKS | 21 ms | 20 ms | -1 ms | over by 1 ms |" in text
    assert "| REQ-001 | sensor | 5 ms | 21 ms |" in text
    assert "a\\|b &lt;x>" in text and "added by hand" in text


def test_missing_sample_is_clear(tmp_path, monkeypatch):
    monkeypatch.setattr("reqbreak.sample.SAMPLES", tmp_path)
    with pytest.raises(FileNotFoundError, match="sample not found"):
        load_sample()
    (tmp_path / "demo.json").write_text(project().model_dump_json(), encoding="utf-8")
    assert load_sample() == project()


def test_report_on_the_real_sample():
    sample = load_sample()
    assert "| end-to-end response | OK | 19 ms | &lt;= 20 ms | 1 ms | 1 ms to spare |" in project_report(sample)
    sample.what_if = [dict(req_id="REQ-001", new_value="7", unit="ms")]
    text = project_report(Project.model_validate(sample.model_dump()))
    assert "| end-to-end response | BREAKS | 21 ms | &lt;= 20 ms | -1 ms | over by 1 ms |" in text
    assert "demo.pdf, page 2" in text and "The sensor shall respond within 5 ms." in text
