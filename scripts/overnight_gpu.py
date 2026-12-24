"""Person 1's overnight run. Restart with the same command; finished items are skipped.

    python scripts/overnight_gpu.py --pilot --out runs/pilot
    python scripts/overnight_gpu.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reqbreak.extract.run import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(default_model="qwen3:8b", default_out="runs/gpu"))
