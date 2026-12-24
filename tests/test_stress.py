import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import overnight_cpu  # noqa: E402
from budget_cases import SCENARIOS, make_case  # noqa: E402


def test_engine_matches_known_answers():
    for seed in range(len(SCENARIOS) * 40):
        case = make_case(seed)
        assert overnight_cpu.compare(case) is None, case


def test_generator_covers_every_outcome():
    cases = [make_case(seed) for seed in range(len(SCENARIOS) * 40)]
    assert {c["scenario"] for c in cases} == set(SCENARIOS)
    assert {c["after"]["status"] for c in cases} == {"ok", "break", "incomplete", "error"}
    assert {c["project"]["items"][-1]["op"] for c in cases} >= {"<", "<=", ">", ">="}


def test_comparison_notices_a_wrong_answer():
    case = make_case(0)
    case["after"] = {**case["after"], "margin": "123456789"}
    assert overnight_cpu.compare(case) is not None
