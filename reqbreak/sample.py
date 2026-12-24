"""The "Load sample" button. Needs no PDF and no model."""
from pathlib import Path

from .schema import Project

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def load_sample(name="demo.json"):
    path = SAMPLES / name
    if not path.is_file():
        raise FileNotFoundError(f"sample not found: {path}")
    return Project.model_validate_json(path.read_text(encoding="utf-8"))
