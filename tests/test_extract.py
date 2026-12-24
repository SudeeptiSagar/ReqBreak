import json

import pytest

from reqbreak.extract import run
from reqbreak.extract.candidates import Candidate, QUANTITY, find_candidates
from reqbreak.extract.checks import exact_quote, has_number, has_unit, problem_with
from reqbreak.extract.model import clean
from reqbreak.extract.normalize import standard_unit


@pytest.mark.parametrize("text", [
    "respond within 5 ms", "a 10-second delay", "at 99.5% uptime", "store 1,000 MB", "heat to 80 \u00b0C",
    "below 20 seconds.", "up to 3.5 kg", "within 5ms",
])
def test_filter_keeps_quantities(text):
    assert QUANTITY.search(text)


@pytest.mark.parametrize("text", ["see section 3.2", "version 4", "REQ-12 applies", "5 users", "in 2004 the"])
def test_filter_skips_other_numbers(text):
    assert not QUANTITY.search(text)


def test_candidates_have_page_and_neighbours():
    pages = ["Intro only.", "First part. The sensor shall respond within 5 ms. Last part."]
    assert find_candidates("a.pdf", pages) == [
        ("a.pdf", 2, "First part.", "The sensor shall respond within 5 ms.", "Last part.")]


def test_number_and_unit_match_whole_tokens():
    assert has_number("5", "within 5 ms") and has_number("5", "is 5.")
    assert has_number("1000", "1,000 MB") and has_number("1,000", "1000 MB")
    assert not has_number("5", "within 15 ms") and not has_number("5", "within 5.1 ms")
    assert has_unit("ms", "within 5ms") and not has_unit("m", "within 5 ms")


def test_checks_catch_invented_text():
    good = {"quote": "respond within 5 ms", "value": "5", "unit": "ms"}
    page = "The sensor shall respond\nwithin 5 ms."
    assert problem_with(good, page) is None
    assert problem_with({**good, "quote": "respond in 5 ms"}, page) == "quote not on page"
    assert problem_with({**good, "value": "6"}, page) == "number not in quote"
    assert problem_with({**good, "unit": "s"}, page) == "unit not in quote"
    assert problem_with(good, page, "Another sentence.") == "quote not in target sentence"


def test_run_restarts_skips_failures_and_partial_lines(tmp_path, monkeypatch):
    rows = [Candidate(f"c{i}", i, "a.pdf", 1, "", f"Item {i} takes 5 ms.", "") for i in range(1, 31)]
    calls = []

    def fake(sentence, *args):
        calls.append(sentence)
        if sentence.startswith("Item 3 "):
            raise run.ModelError("bad")
        return [{"quote": sentence, "name": "x", "op": "==", "value": "5", "unit": "ms"}]

    monkeypatch.setattr(run, "build_candidates", lambda folder: (rows, []))
    monkeypatch.setattr(run, "page_texts", lambda path: ["\n".join(r.sentence for r in rows)])
    monkeypatch.setattr(run, "suggest", fake)
    monkeypatch.setattr(run, "model_ready", lambda: True)
    monkeypatch.setattr("sys.argv", ["x", "--limit", "5", "--stop", "never"])
    assert run.main("m", str(tmp_path)) == 0
    assert len(run.read_lines(tmp_path / "results.jsonl")) == 4
    with (tmp_path / "results.jsonl").open("a") as f:
        f.write('{"id": "half')

    calls.clear()
    monkeypatch.setattr("sys.argv", ["x", "--limit", "7", "--stop", "never"])
    assert run.main("m", str(tmp_path)) == 0
    assert len(calls) == 3  # the failed one once more, plus two new ones
    ids = [r["id"] for r in run.read_lines(tmp_path / "results.jsonl")]
    assert sorted(ids) == ["c1", "c2", "c4", "c5", "c6", "c7"]
    assert json.loads((tmp_path / "summary.json").read_text())["still_failing"] == 1


@pytest.mark.parametrize("written,standard", [
    ("milliseconds", "ms"), ("msec", "ms"), ("Seconds", "s"), ("hrs", "h"), ("%", "%"), ("percent", "%"),
    ("\u00b0C", "\u00b0C"), ("\u00b0 C", "\u00b0C"), ("degrees Celsius", "\u00b0C"), ("KB", "kB"), ("MB", "MB"),
    ("Mb", "Mbit"), ("kW", "kW"), ("mW", "mW"), ("MW", "MW"), ("mA", "mA"), ("days", "d"), ("fps", "fps"),
    ("hour(s)", "h"), ("min.", "min"), ("\u00b5 m", "\u00b5m"), ("bytes", "B"), ("bps", "bit/s"), ("Day", "d"),
    ("Terabytes per day", "TB/d"), ("Min / day", "min/d"), ("Min", "min"), ("HOURS", "h"), ("Feet", "ft"),
    ("MB/sec", "MB/s"), ("Mbps", "Mbit/s"), ("mbps", "Mbit/s"),
    ("inches", "in"), ("Hz", "Hz"), ("kg", "kg"), ("V", "V"), ("m/s", "m/s"), ("years", "year"), ("a", "year"), ("months", "month"),
])
def test_units_become_standard(written, standard):
    assert standard_unit(written) == standard


@pytest.mark.parametrize("word", ["users", "units", "clocks", "pages", "people", "cents", "pt", "$", "", "per",
                                  "items/day", "hours a day"])
def test_unknown_unit_is_refused(word):
    with pytest.raises(ValueError):
        standard_unit(word)


@pytest.mark.parametrize("written", ["MB/s", "MB per day", "kg/m^3", "m/s^2", "kbit/s", "TB/d", "\u00b0C", "%", "year"])
def test_standard_and_compound_units_pass(written):
    assert standard_unit(standard_unit(written)) == standard_unit(written)


def test_every_filter_unit_is_known():
    for word in ("minutes months years weeks kilometers metres feet miles mg pounds volts amps joules newtons "
                 "pascals km/h mph kPa psi bar GHz bytes bits kbps Mbps rpm dpi pixels dB \u00b5s \u00b5m").split():
        assert standard_unit(word)


def test_clean_keeps_original_text():
    item = clean({"quote": "hold 1,000 milliseconds", "name": "hold", "op": "<=", "value": "1,000",
                  "unit": "milliseconds"})
    assert (item["value"], item["unit"], item["kind"]) == ("1000", "ms", "limit")
    assert (item["original_value"], item["original_unit"]) == ("1,000", "milliseconds")


def test_lost_minus_sign_is_caught():
    text = "from -20\u00b0C to +55\u00b0C"
    assert has_number("-20", text) and has_number("55", text) and has_number("+55", text)
    assert not has_number("20", text)
    assert not has_number("20", "\u221220 C") and has_number("8", "within 5-8 seconds")


def test_quote_is_copied_from_the_source():
    source = "At a  minimum of\nevery 60 seconds, the system"
    assert exact_quote("at a minimum of every 60 seconds", source) == "At a  minimum of\nevery 60 seconds"
    assert exact_quote("every 61 seconds", source) is None and exact_quote(" ", source) is None
