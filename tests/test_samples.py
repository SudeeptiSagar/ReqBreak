from pathlib import Path

from reqbreak.engine import evaluate
from reqbreak.extract.candidates import find_candidates, page_texts
from reqbreak.extract.checks import problem_with
from reqbreak.schema import Project, WhatIf

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_demo_quotes_are_in_the_pdf_and_found_by_the_filter():
    project = Project.model_validate_json((SAMPLES / "demo.json").read_text(encoding="utf-8"))
    pages = page_texts(SAMPLES / "demo.pdf")
    found = " ".join(row[3] for row in find_candidates("demo.pdf", pages))
    for item in project.items:
        raw = {"quote": item.quote, "value": item.original_value, "unit": item.original_unit}
        assert problem_with(raw, pages[item.page - 1]) is None
        assert item.quote in found


def test_demo_passes_then_breaks_by_1_ms():
    project = Project.model_validate_json((SAMPLES / "demo.json").read_text(encoding="utf-8"))
    assert [c.before.status for c in evaluate(project)] == ["ok", "ok"]
    project.what_if = [WhatIf(req_id="REQ-001", new_value="7", unit="ms")]
    timing, power = evaluate(project)
    assert timing.newly_broken and timing.after.message == "over by 1 ms"
    assert not power.newly_broken
