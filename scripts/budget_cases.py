"""Random budgets with known answers for the engine stress test.

Answers come from whole-number arithmetic on the hand-written table below. This file must
never import the engine: otherwise it would only prove that the engine agrees with itself.
"""
import random
from fractions import Fraction

# Size of each unit in the smallest unit of its group.
GROUPS = {
    "time": {"us": 1, "ms": 10**3, "s": 10**6, "min": 60 * 10**6, "h": 3600 * 10**6},
    "power": {"mW": 1, "W": 10**3, "kW": 10**6, "MW": 10**9},
    "mass": {"mg": 1, "g": 10**3, "kg": 10**6},
    "length": {"mm": 1, "cm": 10, "m": 10**3, "km": 10**6},
    "voltage": {"mV": 1, "V": 10**3, "kV": 10**6},
    "data": {"bit": 1, "B": 8, "kB": 8 * 10**3, "MB": 8 * 10**6, "GB": 8 * 10**9},
}
SCENARIOS = ["normal", "exact", "tiny_miss", "tiny_spare", "what_if_term", "what_if_limit", "wrong_direction",
             "wrong_units", "not_accepted", "missing", "not_confirmed", "limit_is_value", "temp_single", "temp_sum"]
SAME_WAY = {"<=": ["==", "<", "<="], "<": ["==", "<", "<="], ">=": ["==", ">", ">="], ">": ["==", ">", ">="]}
OTHER_WAY = {"<=": [">", ">="], "<": [">", ">="], ">=": ["<", "<="], ">": ["<", "<="]}


def write(amount, size):
    """amount / size as exact decimal text, or None if the decimal never ends."""
    whole, rest = divmod(abs(amount), size)
    digits = ""
    while rest and len(digits) < 25:
        digit, rest = divmod(rest * 10, size)
        digits += str(digit)
    if rest:
        return None
    return ("-" if amount < 0 else "") + str(whole) + ("." + digits if digits else "")


def express(rng, amount, units):
    """Write an amount in a random unit that can hold it exactly."""
    names = list(units)
    rng.shuffle(names)
    for name in names:
        text = write(amount, units[name])
        if text is not None:
            return text, name
    raise AssertionError("the smallest unit always works")


def item(item_id, op, value, unit, status="accepted"):
    return {"id": item_id, "name": item_id, "kind": "value" if op == "==" else "limit", "op": op, "value": value,
            "unit": unit, "source": "manual", "original_value": value, "original_unit": unit, "status": status}


def verdict(op, total, limit):
    good = {"<=": total <= limit, "<": total < limit, ">=": total >= limit, ">": total > limit}[op]
    return "ok" if good else "break"


def answer(op, total, limit, size):
    """Expected status and exact margin in the limit's unit."""
    room = limit - total if op[0] == "<" else total - limit
    return {"status": verdict(op, total, limit), "margin": str(Fraction(room, size))}


def make_case(seed):
    rng = random.Random(seed)
    scenario = SCENARIOS[seed % len(SCENARIOS)]
    op = rng.choice(list(SAME_WAY))
    what_if = []

    if scenario.startswith("temp"):
        count = 1 if scenario == "temp_single" else rng.randint(2, 4)
        temps = [rng.randint(-400, 2000) for _ in range(count)]  # tenths of a degree C
        bound = rng.choice([temps[0], rng.randint(-400, 2000)])
        items = [item(f"T{i}", rng.choice(SAME_WAY[op]), write(t, 10), "\u00b0C") for i, t in enumerate(temps)]
        items.append(item("L", op, write(bound, 10), "\u00b0C"))
        after = before = answer(op, temps[0], bound, 10) if count == 1 else {"status": "error"}
    else:
        units = GROUPS[rng.choice(list(GROUPS))]
        top = 10 ** rng.randint(1, 10)
        amounts = [rng.randint(0, top) for _ in range(rng.randint(1, 8))]
        total = sum(amounts)
        limit = {"exact": total, "tiny_miss": total - 1 if op[0] == "<" else total + 1,
                 "tiny_spare": total + 1 if op[0] == "<" else total - 1}.get(scenario, rng.randint(0, 2 * total + 1))
        items = [item(f"T{i}", rng.choice(SAME_WAY[op]), *express(rng, a, units)) for i, a in enumerate(amounts)]
        limit_text, limit_unit = express(rng, limit, units)
        items.append(item("L", op, limit_text, limit_unit))
        before = after = answer(op, total, limit, units[limit_unit])
        victim = rng.randrange(len(amounts))

        if scenario == "what_if_term":
            new = rng.randint(0, 2 * top)
            text, unit = express(rng, new, units)
            what_if = [{"req_id": f"T{victim}", "new_value": text, "unit": unit}]
            after = answer(op, total - amounts[victim] + new, limit, units[limit_unit])
        elif scenario == "what_if_limit":
            new = rng.randint(0, 2 * total + 1)
            text, unit = express(rng, new, units)
            what_if = [{"req_id": "L", "new_value": text, "unit": unit}]
            after = answer(op, total, new, units[unit])
        elif scenario == "wrong_direction":
            wrong = rng.choice(OTHER_WAY[op])
            items[victim].update(op=wrong, kind="limit")
            before = after = {"status": "error"}
        elif scenario == "wrong_units":
            other = next(g for g in rng.sample(list(GROUPS), 2) if GROUPS[g] is not units)
            bad = rng.choice(list(GROUPS[other]))
            items[victim].update(unit=bad, original_unit=bad)
            before = after = {"status": "error"}
        elif scenario == "not_accepted":
            rng.choice(items)["status"] = rng.choice(["suggested", "rejected"])
            before = after = {"status": "incomplete"}
        elif scenario == "missing":
            del items[rng.randrange(len(items))]
            before = after = {"status": "incomplete"}
        elif scenario == "limit_is_value":
            items[-1].update(op="==", kind="value")
            before = after = {"status": "error"}
        elif scenario == "not_confirmed":
            before = after = {"status": "incomplete"}
        count = len(amounts)

    budget = {"id": "B", "name": "b", "terms": [f"T{i}" for i in range(count)], "limit": "L",
              "confirmed": scenario != "not_confirmed"}
    return {"seed": seed, "scenario": scenario,
            "project": {"schema_version": 1, "items": items, "budgets": [budget], "what_if": what_if},
            "before": before, "after": after}
