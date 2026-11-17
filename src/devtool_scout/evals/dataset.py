import json
from pathlib import Path
from typing import Literal

from .models import GoldenCase

DEFAULT_DATASET_PATH = Path("evals/dataset/golden.json")


def load_golden_cases(path: Path | str = DEFAULT_DATASET_PATH) -> list[GoldenCase]:
    dataset_path = Path(path)
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"Golden dataset must be a list: {dataset_path}")
    return [GoldenCase.model_validate(item) for item in raw]


def select_cases(cases: list[GoldenCase], subset: Literal["smoke", "full"]) -> list[GoldenCase]:
    if subset == "smoke":
        return [case for case in cases if case.subset == "smoke"]
    return cases
