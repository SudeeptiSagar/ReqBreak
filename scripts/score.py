"""Score a run against the labels.

    python scripts/score.py runs/gpu --split tuning
    python scripts/score.py runs/final-8b --split reported

Mistakes are listed only for the tuning half, so the reported half stays unseen.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reqbreak.extract.run import read_lines  # noqa: E402
from reqbreak.extract.score import merge_labels, score  # noqa: E402


def read(name):
    path = ROOT / "labels" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


parser = argparse.ArgumentParser()
parser.add_argument("run")
parser.add_argument("--split", choices=["tuning", "reported", "fresh"], required=True)
args = parser.parse_args()
if args.split == "fresh":  # labelled after the extraction code was frozen
    labels, source, positions = merge_labels(read("fresh"), {}), "AI (labels/README.md)", range(601, 651)
else:
    labels = merge_labels({**read("person1"), **read("person2")}, {**read("check1"), **read("check2")})
    source = "human"
    if len(labels) < 100:
        labels, source = merge_labels(read("claude"), {}), "AI (labels/README.md)"
    positions = range(1, 101, 2) if args.split == "tuning" else range(2, 101, 2)
print(f"Labels: {source}", file=sys.stderr)
result = score(labels, read_lines(Path(args.run) / "results.jsonl"), positions)
if args.split != "tuning":
    del result["mistakes"]
print(json.dumps(result, indent=2))
