import re
from fractions import Fraction

import pytest

from reqbreak.engine import edit_budget, evaluate
from reqbreak.engine.units import get_unit, show
from reqbreak.extract.normalize import standard_unit
from reqbreak.schema import Budget, Project, Requirement, WhatIf


def item(id, op, value, unit, status="accepted"):
    return Requirement(id=id, name=id, kind="value" if op == "==" else "limit", op=op, value=value, unit=unit,
                       source="manual", original_value=value, original_unit=unit, status=status)


def project(terms, limit, changes=(), confirmed=True):
    """terms and limit are (op, value, unit); changes are (id, value, unit)."""
    items = [item(f"T{i}", *t) for i, t in enumerate(terms, 1)] + [item("L", *limit)]
    return Project(items=items, budgets=[Budget(id="B", name="b", terms=[i.id for i in items[:-1]], limit="L",
                                                confirmed=confirmed)],
                   what_if=[WhatIf(req_id=i, new_value=v, unit=u) for i, v, u in changes])


def check(*args, **kwargs):
    return evaluate(project(*args, **kwargs))[0]


DEMO = [("<=", "5", "ms"), ("<=", "8", "ms"), ("<=", "6", "ms")]


def test_prd_example():
    p = project(DEMO, ("<=", "20", "ms"), [("T1", "7", "ms")])
    saved = p.model_dump_json()
    change = evaluate(p)[0]
    assert (change.before.status, change.before.message) == ("ok", "1 ms to spare")
    assert (change.after.status, change.after.message) == ("break", "over by 1 ms")
    assert change.after.total == 21 and change.newly_broken and change.after.changed == ["T1"]
    assert change.after.calculation == "7 ms + 8 ms + 6 ms = 21 ms; limit <= 20 ms"
    assert p.model_dump_json() == saved


@pytest.mark.parametrize("op,term_op,status", [("<=", "<=", "ok"), ("<", "<=", "break"), ("<", "<", "break"),
                                               (">=", ">=", "ok"), (">", ">=", "break")])
def test_exactly_on_the_limit(op, term_op, status):
    assert check([(term_op, "12", "ms"), ("==", "8", "ms")], (op, "20", "ms")).before.status == status


@pytest.mark.parametrize("op,term_op", [("<=", ">="), ("<", ">"), (">=", "<="), (">", "<")])
def test_wrong_direction_terms_are_refused(op, term_op):
    result = check([(term_op, "1", "ms")], (op, "20", "ms")).before
    assert result.status == "error" and result.total is None


def test_minimum_budget_reports_shortfall():
    assert check([(">=", "3", "h")], (">=", "200", "min")).before.message == "short by 20 min"


def test_mixed_units_are_exact():
    assert check([("==", "0.1", "s"), ("==", "0.2", "s")], ("<=", "300", "ms")).before.margin == 0
    # 20 s is a third of a minute, which decimals cannot hold exactly
    assert check([("==", "20", "s")] * 3, ("<=", "1", "min")).before.margin == 0


@pytest.mark.parametrize("a,b", [("ms", "W"), ("kbit/s", "Hz"), ("rpm", "Hz"), ("%", "deg"), ("dB", "dBm")])
def test_incompatible_units_are_refused(a, b):
    result = check([("==", "1", a)], ("<=", "20", b)).before
    assert result.status == "error" and a in result.message and b in result.message


def test_temperatures_only_in_single_checks():
    assert check([("==", "80", "\u00b0C")], ("<=", "95", "\u00b0C")).before.message == "15 \u00b0C to spare"
    assert check([("==", "212", "\u00b0F")], ("<=", "100", "\u00b0C")).before.margin == 0
    assert check([("==", "80", "\u00b0C")] * 2, ("<=", "200", "\u00b0C")).before.status == "error"
    assert check([("==", "80", "K")] * 2, ("<=", "200", "\u00b0C")).before.status == "error"


@pytest.mark.parametrize("status", ["suggested", "rejected"])
def test_unaccepted_items_give_no_total(status):
    p = project(DEMO, ("<=", "20", "ms"))
    p.items[1].status = status
    result = evaluate(p)[0].before
    assert result.status == "incomplete" and result.total is None


def test_unconfirmed_and_missing_are_incomplete():
    assert check(DEMO, ("<=", "20", "ms"), confirmed=False).before.status == "incomplete"
    p = project(DEMO, ("<=", "20", "ms"))
    p.budgets[0].terms.append("GONE")
    assert evaluate(p)[0].before.status == "incomplete"


def test_limit_must_be_a_separate_limit():
    assert check(DEMO, ("==", "20", "ms")).before.status == "error"
    p = project(DEMO, ("<=", "20", "ms"))
    p.budgets[0].terms.append("L")
    assert evaluate(p)[0].before.status == "error"


def test_what_if_can_change_the_limit_or_be_refused():
    assert check(DEMO, ("<=", "20", "ms"), [("L", "0.018", "s")]).after.message == "over by 0.001 s"
    assert check(DEMO, ("<=", "20", "ms"), [("T1", "7", "W")]).after.status == "error"
    with pytest.raises(ValueError):
        check(DEMO, ("<=", "20", "ms"), [("NOPE", "7", "ms")])


def test_editing_a_budget_needs_confirming_again():
    budget = Budget(id="B", name="b", terms=["a", "b"], limit="L", confirmed=True)
    assert not edit_budget(budget, terms=["a"]).confirmed
    assert not edit_budget(budget, limit="M").confirmed
    assert edit_budget(budget, terms=["a", "b"]).confirmed


def test_engine_knows_every_unit_the_extractor_produces():
    words = ("ms us ns s min h days weeks months years km cm mm m ft in mi km/h m/s mph kg mg g lbs kW mW MW W kV mV V "
             "mA A kWh Wh J N kPa MPa Pa bar psi kHz MHz GHz Hz K KB MB GB TB kbps Mbps Gbps bits % rpm fps dpi "
             "pixels dB dBm degrees \u00b5s \u00b5m \u00b0C \u00b0F").split()
    for word in words:
        assert get_unit(standard_unit(word)), word


@pytest.mark.parametrize("value,text", [(Fraction(21), "21"), (Fraction(-1, 1000), "-0.001"),
                                        (Fraction(1, 3), "about 0.333333"), (Fraction(0), "0"),
                                        (Fraction(123456789012345678901, 10), "12345678901234567890.1")])
def test_show(value, text):
    assert show(value) == text
