"""ReqBreak against the model doing the maths itself, on 50 budgets with known answers.

    python scripts/compare_maths.py --out runs/maths-8b.json

The expected answer is worked out here in whole microseconds, without the engine.
"""
import argparse
import json
import random
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reqbreak.engine import evaluate  # noqa: E402
from reqbreak.extract.model import OLLAMA_URL  # noqa: E402
from reqbreak.schema import Project  # noqa: E402

SIZE = {"us": 1, "ms": 1000, "s": 1_000_000}
# Numbers, not text: with text fields the model left answers blank after correct working.
FORMAT = {"type": "object", "properties": {
    "working": {"type": "string"}, "total_ms": {"type": "number"}, "breaks": {"type": "boolean"},
    "margin_ms": {"type": "number"}}, "required": ["working", "total_ms", "breaks", "margin_ms"]}


def text(micro, unit):
    return format((Decimal(micro) / SIZE[unit]).normalize(), "f")


def make_cases(count=50, seed=20261225):
    """Budgets of 3 to 6 parts: some clearly fine, some exact, some over by a little."""
    rng, cases = random.Random(seed), []
    for n in range(count):
        parts = []
        for _ in range(rng.randint(3, 6)):
            unit = rng.choice(["us", "ms", "ms", "s"])
            steps = {"us": (50, 9000, 10), "ms": (1000, 400_000, 100), "s": (100_000, 2_000_000, 10_000)}[unit]
            parts.append((rng.randrange(*steps), unit))
        total = sum(p[0] for p in parts)
        op = rng.choice(["<=", "<"])
        limit = total + rng.choice([0, 100, -100, 1000, -1000, 50_000, -50_000])
        margin = limit - total
        cases.append({"id": n + 1, "terms": [[text(v, u), u] for v, u in parts], "op": op,
                      "limit": [text(limit, "ms"), "ms"], "total_ms": text(total, "ms"),
                      "margin_ms": text(margin, "ms"), "breaks": margin < 0 or (op == "<" and margin == 0)})
    return cases


def ask(case, model):
    terms = "\n".join(f"- part {i}: {v} {u}" for i, (v, u) in enumerate(case["terms"], 1))
    rule = "at most" if case["op"] == "<=" else "strictly less than"
    prompt = (f"These parts run one after another:\n{terms}\nThe total must be {rule} {case['limit'][0]} ms.\n"
              "Work it out step by step in 'working'. Then give total_ms, margin_ms (limit minus total, negative if "
              "over) as plain numbers, and breaks (true if the rule is broken).")
    reply = requests.post(f"{OLLAMA_URL}/api/chat", timeout=180, json={
        "model": model, "stream": False, "think": False, "format": FORMAT,
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 1500, "seed": 1},
        "messages": [{"role": "user", "content": prompt}]})
    reply.raise_for_status()
    return json.loads(reply.json()["message"]["content"], parse_float=str, parse_int=str)


def engine_right(case):
    def item(name, value, unit, op):
        return {"id": name, "name": name, "kind": "limit", "op": op, "value": value, "unit": unit,
                "source": "manual", "original_value": value, "original_unit": unit, "status": "accepted"}
    terms = [item(f"T{i}", v, u, "<=") for i, (v, u) in enumerate(case["terms"])]
    result = evaluate(Project.model_validate({
        "items": [*terms, item("L", *case["limit"], case["op"])],
        "budgets": [{"id": "B", "name": "b", "terms": [t["id"] for t in terms], "limit": "L",
                     "confirmed": True}]}))[0].before
    return (result.total == Fraction(case["total_ms"]) and result.margin == Fraction(case["margin_ms"])
            and (result.status == "break") is case["breaks"])


def same(answer, expected):
    try:
        # 49.99999999999999 counts as 50: that is number formatting, not a maths mistake
        return abs(Decimal(answer) - Decimal(expected)) < Decimal("0.000001")
    except (TypeError, ValueError, ArithmeticError):
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3:8b")
    parser.add_argument("--out", default="runs/maths.json")
    args = parser.parse_args()
    rows = []
    for case in make_cases():
        try:
            answer = ask(case, args.model)
            row = {"total": same(answer["total_ms"], case["total_ms"]),
                   "margin": same(answer["margin_ms"], case["margin_ms"]),
                   "verdict": answer["breaks"] is case["breaks"], "answer": answer}
        except (requests.RequestException, ValueError, KeyError) as error:
            row = {"total": False, "margin": False, "verdict": False, "error": str(error)}
        rows.append({**case, **row, "reqbreak": engine_right(case)})
    summary = {"model": args.model, "cases": len(rows), **{f"{k}_right": sum(r[k] for r in rows)
               for k in ("total", "margin", "verdict")},
               "all_right": sum(r["total"] and r["margin"] and r["verdict"] for r in rows),
               "reqbreak_all_right": sum(r["reqbreak"] for r in rows),
               "errors": sum("error" in r for r in rows)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
