import pytest

from reqbreak.csv_import import import_budgets
from reqbreak.engine import evaluate
from reqbreak.schema import Project

GOOD = """budget,role,name,op,value,unit
response,term,sensor,<=,"5,000",microseconds
response,term,processing,<=,8,ms

response,limit,response limit,<=,20,ms
"""


def test_import_is_only_a_suggestion_until_confirmed():
    items, budgets = import_budgets(("\ufeff" + GOOD).encode(), first_item=3)
    assert [i.id for i in items] == ["REQ-003", "REQ-004", "REQ-005"]
    assert (items[0].value, items[0].original_value) == ("5000", "5,000")
    assert evaluate(Project(items=items, budgets=budgets))[0].before.status == "incomplete"
    for row in items:
        row.status = "accepted"
    budgets[0].confirmed = True
    assert evaluate(Project(items=items, budgets=budgets))[0].before.message == "7 ms to spare"


@pytest.mark.parametrize("text,message", [
    ("a,b\n1,2\n", "Missing columns"), (GOOD.splitlines()[0], "no rows"), ("", "Missing columns"),
    (GOOD.replace("8,ms", "eight,ms"), "Line 3"), (GOOD.replace("8,ms", "8,users"), "Line 3"),
    (GOOD.replace("processing,<=", "processing,="), "op must be"), (GOOD.replace("response,limit", "x,limit"), "needs"),
    (GOOD + "response,limit,again,<=,9,ms\n", "already has a limit"), (GOOD.replace("limit,<=", "limit,=="), "a limit needs"),
])
def test_clear_errors(text, message):
    with pytest.raises(ValueError, match=message):
        import_budgets(text)


def test_excel_encoding_problem_is_explained():
    with pytest.raises(ValueError, match="UTF-8"):
        import_budgets(GOOD.replace("sensor", "caf\u00e9").encode("cp1252"))
