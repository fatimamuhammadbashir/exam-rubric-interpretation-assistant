"""Shared fixtures for the exam rubric interpretation assistant tests."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.analysis import analyze_rubric
from src.config import load_config
from src.loader import load_rubric

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RUBRICS = PROJECT_ROOT / "data" / "rubrics"
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


class TempProjectCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.config = load_config()
        self.config["storage"]["analysis_dir"] = str(self.tmp / "var" / "analyses")
        self.config["storage"]["review_dir"] = str(self.tmp / "var" / "reviews")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def write_json(self, name: str, payload: Any) -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

    def write_text(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return path

    def load_sample(self, name: str = "sample_rubric.json") -> dict[str, Any]:
        return load_rubric(RUBRICS / name, self.config)

    def analyze_sample(self, name: str = "sample_rubric.json") -> dict[str, Any]:
        return analyze_rubric(
            self.load_sample(name), config=self.config, now=FIXED_NOW
        )


def sample_payload(name: str = "sample_rubric.json") -> dict[str, Any]:
    return json.loads((RUBRICS / name).read_text(encoding="utf-8"))


def sample_copy(name: str = "sample_rubric.json") -> dict[str, Any]:
    return copy.deepcopy(sample_payload(name))


def make_criterion(
    *,
    criterion_id: str = "C1",
    title: str = "Criterion One",
    points: int | float = 50,
    weight: int | float | None = 50,
    examples: list[str] | None = None,
    levels: list[dict[str, Any]] | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    if examples is None:
        examples = ["A rubric-supplied example for this criterion."]
    if levels is None:
        levels = [
            {
                "label": "Exemplary",
                "points": points,
                "descriptor": "Meets the full descriptor.",
            },
            {
                "label": "Developing",
                "points": round(float(points) * 0.6, 2),
                "descriptor": "Meets part of the descriptor.",
            },
        ]
    criterion: dict[str, Any] = {
        "criterion_id": criterion_id,
        "title": title,
        "description": "Explains the required idea with accurate evidence.",
        "max_points": points,
        "levels": levels,
        "examples": examples,
    }
    if weight is not None:
        criterion["weight_percent"] = weight
    criterion.update(overrides)
    return criterion


def make_rubric(
    *,
    criteria: list[dict[str, Any]] | None = None,
    total_points: int | float = 100,
    exam_id: str = "TEST-101",
    title: str = "Test Exam",
    **exam_overrides: Any,
) -> dict[str, Any]:
    if criteria is None:
        criteria = [
            make_criterion(criterion_id="C1", title="First Criterion", points=50),
            make_criterion(criterion_id="C2", title="Second Criterion", points=50),
        ]
    exam: dict[str, Any] = {
        "exam_id": exam_id,
        "title": title,
        "subject": "Test Subject",
        "grade_level": "Grade 10",
        "total_points": total_points,
        "passing_points": 60,
        "source": "Test Department",
    }
    exam.update(exam_overrides)
    return {
        "schema_version": "1.0",
        "exam": exam,
        "criteria": criteria,
    }
