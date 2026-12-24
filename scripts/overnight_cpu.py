"""Person 2's overnight run. Restart with the same command; finished work is skipped.

Stage A checks the engine on random budgets with known answers.
Stage B extracts requirements with a small model on the CPU, in the same order as the GPU run.

    python scripts/overnight_cpu.py --pilot --out runs/cpu-pilot
    python scripts/overnight_cpu.py
"""
import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from budget_cases import make_case  # noqa: E402

from reqbreak.engine import evaluate  # noqa: E402
from reqbreak.extract import run  # noqa: E402
from reqbreak.schema import Project  # noqa: E402


def compare(case):
    """None if the engine agrees with the known answer, otherwise what it said."""
    try:
        change = evaluate(Project.model_validate(case["project"]))[0]
    except Exception as error:
        return {"crash": repr(error)}
    got = {}
    for side in ("before", "after"):
        result = getattr(change, side)
        got[side] = {"status": result.status}
        if result.margin is not None:
            got[side]["margin"] = str(result.margin)
    return None if got == {"before": case["before"], "after": case["after"]} else got


def engine_stage(out, budgets):
    started, tested, mismatches = time.perf_counter(), Counter(), []
    for seed in range(budgets):
        case = make_case(seed)
        tested[case["scenario"]] += 1
        got = compare(case)
        if got is not None:
            mismatches.append({**case, "engine_said": got})
    report = {"budgets": budgets, "mismatches": len(mismatches), "by_scenario": dict(tested),
              "seconds": round(time.perf_counter() - started, 1),
              "finished": datetime.now().isoformat(timespec="seconds"), "failed_cases": mismatches[:200]}
    out.mkdir(parents=True, exist_ok=True)
    (out / "engine.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"engine: {budgets} budgets, {len(mismatches)} mismatches, {report['seconds']}s", flush=True)
    return len(mismatches)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--out", default="runs/cpu")
    parser.add_argument("--budgets", type=int, default=10_000)
    parser.add_argument("--engine-only", action="store_true")
    args, rest = parser.parse_known_args()
    failed = engine_stage(Path(args.out), args.budgets)
    if args.engine_only:
        sys.exit(1 if failed else 0)
    # A CPU can need minutes for a long answer; the default limit suits a GPU.
    run.suggest = partial(run.suggest, timeout=600)
    sys.argv = [sys.argv[0], "--out", args.out, *rest]
    sys.exit(run.main(default_model="qwen3:4b", default_out=args.out) or (1 if failed else 0))
