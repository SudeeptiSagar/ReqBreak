from reqbreak.extract import pdf
from reqbreak.extract.sentences import split_page
from reqbreak.project import budget_ideas, manual_item
from reqbreak.schema import Project

BULLETS = "\n".join(f"\u00b7 The system shall answer request number {n} from the user in less than {n} seconds. "
                    for n in range(1, 21))


def test_long_bullet_lists_are_not_lost():
    rows = pdf._rows("a.pdf", ["5.1 Performance Requirements\n" + BULLETS])
    assert len(rows) == 20


def test_long_text_is_cut_but_nothing_is_dropped():
    text = "\n".join(["words that go on and on without any full stop"] * 30 + ["it takes 5", "ms to answer"])
    parts = split_page(text)
    assert " ".join(parts) == " ".join(text.split())
    assert max(map(len, parts)) < 700 and any("5 ms" in p for p in parts)


def test_a_unit_on_the_next_line_stays_with_its_number():
    assert split_page("for 10 \nmin. \nor 5\nm. long") == ["for 10 min. or 5 m. long"]
    assert split_page("Rules\na) first\n2. second") == ["Rules", "a) first", "2. second"]


def test_likely_budgets():
    project = Project()
    for name, value, unit in (("sensor time", "5", "ms"), ("motor time", "0.006", "s"), ("sensor power", "2", "W"),
                              ("system time", "20", "ms"), ("system power", "9", "W")):
        project.items = [*project.items, manual_item(project, name, "<=", value, unit)]
    assert budget_ideas(project) == [(["REQ-001", "REQ-002"], "REQ-004")]  # one part is not enough for power


def test_numbers_printed_after_the_sentence():
    """As in the TCS document: each [SSS...] belongs to the sentence before it."""
    from reqbreak.extract.document import read_pages
    page = "".join(f"The system shall answer request {'abcdefgh'[n]} within {n + 2} seconds. \n[SSS{n:03d}] \n" for n in range(8))
    statements, items, _, _ = read_pages([page + "The pump shall stop on demand [SSS900]\n\nThe end."], "x.pdf")
    assert [s.ref for s in statements] == [f"SSS{n:03d}" for n in range(8)] + ["SSS900"]
    assert statements[1].text == "The system shall answer request b within 3 seconds." and items[1].value == "3"
    front = "".join(f"[SRS{n:03d}] The system shall do task {'abcdefgh'[n]} at once. \n" for n in range(8))
    assert [s.ref for s in read_pages([front], "x.pdf")[0]] == [f"SRS{n:03d}" for n in range(8)]
