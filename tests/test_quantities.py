import pytest

from reqbreak.extract import model
from reqbreak.extract.quantities import find_quantities, quote_around


@pytest.mark.parametrize("sentence,expected", [
    ("shall not exceed 5 kg", "<= 5 kg"),
    ("no more than 4 W", "<= 4 W"),
    ("shall not be less than 3 V", ">= 3 V"),
    ("a minimum data rate of 10 Hz", ">= 10 Hz"),
    ("every 2 seconds or less", "<= 2 seconds"),
    ("cannot be greater than 5 V", "<= 5 V"),
    ("can't be less than 5 V", ">= 5 V"), ("can't be more than 5 V", "<= 5 V"),
    ("cannot be less than 5 V", ">= 5 V"), ("another device uses more than 5 V", "> 5 V"),
    ("greater than 5 V", "> 5 V"),
    ("over the 5 kg range", "== 5 kg"),
    ("takes about 9 hours", "== 9 hours"),
    ("from -20\u00b0C to +55\u00b0C", ">= -20 \u00b0C, <= 55 \u00b0C"),
    ("between 5 and 10 ms", ">= 5 ms, <= 10 ms"),
    (">8,000ft AGL, range (3-5km)", "> 8,000 ft, >= 3 km, <= 5 km"),
    ("not for more than 2 hours in a day, and no more than 4 hours in a month", "<= 2 hours, <= 4 hours"),
    ("the maximum is 5 V. The current is 3 A", "<= 5 V, == 3 A"),
    ("in steps of 10^-1 meters", ""), ("8 in total", ""), ("option 1 in 5.2", ""), ("Table 5A-3 in Appendix 5A shows", ""),
    ("17.2 A selection shall be provided", ""), ("costs $5 M", ""), ("version 5.0 and 6.0", ""),
])
def test_numbers_and_rules(sentence, expected):
    assert ", ".join(f"{q.op} {q.value} {q.unit}" for q in find_quantities(sentence)) == expected


def test_a_size_inside_a_name_is_marked():
    first, second = find_quantities("The Hale 5m Telescope weighs 9 kg")
    assert first.is_name and not second.is_name


def test_long_quotes_are_cut_but_keep_the_number():
    sentence = "word " * 100 + "takes 5 ms " + "word " * 100
    quote = quote_around(sentence, find_quantities(sentence)[0])
    assert "takes 5 ms" in quote and quote in sentence and len(quote) < 300


def test_model_only_names_and_filters(monkeypatch):
    answers = [{"number": 2, "name": "gap", "keep": False}, {"number": 1, "name": "tone", "keep": True}]
    monkeypatch.setattr(model, "_chat", lambda *a: answers)
    first, second = model.suggest("tone 70ms, minimum gap 65ms")
    assert (first["name"], first["op"], first["value"], first["keep"]) == ("tone", "==", "70", True)
    assert (second["op"], second["value"], second["keep"]) == (">=", "65", False)
    monkeypatch.setattr(model, "_chat", lambda *a: answers[:1])
    with pytest.raises(model.ModelError):
        model.suggest("tone 70ms, minimum gap 65ms")
