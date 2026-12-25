import pytest

from reqbreak.quality import check_wording, is_requirement


@pytest.mark.parametrize("text, kind, words", [
    ("The search shall be faster than before.", "vague", "faster"),
    ("The screen shall be easy to read.", "vague", "easy"),
    ("The pump shall restart where possible.", "escape", "where possible"),
    ("The storage life shall be TBD.", "open", "TBD"),
    ("The motor shall log faults and shall alert the operator.", "several", None),
])
def test_flags_what_nobody_can_test(text, kind, words):
    flags = [f for f in check_wording(text) if f.kind == kind]
    assert flags and flags[0].ask
    if words:
        assert flags[0].words.lower() == words.lower() and text[flags[0].start:flags[0].end].lower() == words.lower()


@pytest.mark.parametrize("text", [
    "The sensor shall respond within 5 ms.",
    "The front arm shall weigh no more than 118 g.",
    "The door shall lock when the key is removed.",
])
def test_clear_requirements_are_left_alone(text):
    assert not check_wording(text)


def test_only_sentences_that_require_something_count():
    assert is_requirement("The pump shall stop.") and not is_requirement("This chapter describes the pump.")
