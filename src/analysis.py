"""End-to-end rubric analysis orchestration."""

from __future__ import annotations

import re
from typing import Any

from .checklist import build_checklist
from .config import load_config
from .criteria import (
    computed_weight_total,
    criteria_points_total,
    declared_weight_total,
    rubric_fingerprint,
)
from .explanations import GRADE_POLICY, draft_explanations
from .time_utils import utc_timestamp
from .validator import validate_rubric

LIMITATIONS = [
    "Mismatch checks are structural and arithmetic. Contradictions that exist only in prose still require human reading.",
    "The assistant quotes the rubric's own examples and never invents a replacement when an example is missing.",
    "No student work is scored, no grade is calculated, and no final grade is assigned.",
    "Supported uploads are structured JSON and the documented Markdown/plain-text format; PDF, DOCX, and image files are not parsed.",
]


def analyze_rubric(
    rubric: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
    now: Any = None,
) -> dict[str, Any]:
    """Run extraction checks, explanation drafting, and checklist generation."""

    cfg = config or load_config()
    mismatches = validate_rubric(rubric, cfg)
    explanations = draft_explanations(rubric, mismatches, cfg)
    checklist = build_checklist(rubric, mismatches, explanations)
    generated_at = utc_timestamp(now)
    fingerprint = rubric_fingerprint(rubric)

    exam = rubric.get("exam", {})
    criteria = rubric.get("criteria", [])
    points_total = criteria_points_total(criteria)
    declared_total = exam.get("total_points")
    points_difference = (
        round(float(declared_total) - float(points_total), 4)
        if isinstance(declared_total, (int, float))
        and not isinstance(declared_total, bool)
        else None
    )
    any_declared_weight = any(
        criterion.get("declared_weight_present") for criterion in criteria
    )
    example_count = sum(len(criterion.get("examples", [])) for criterion in criteria)
    missing_example_count = sum(
        1 for criterion in criteria if not criterion.get("examples")
    )

    raw_exam_id = exam.get("exam_id") or "UNIDENTIFIED-RUBRIC"
    safe_exam_id = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_exam_id).strip("-._")[:60].upper()
    analysis_id = f"ANALYSIS-{safe_exam_id or 'RUBRIC'}-{fingerprint[:8].upper()}"

    history = [
        {
            "timestamp_utc": generated_at,
            "action": "analysis_created",
            "actor": "system",
            "review_status": "pending_human_review",
            "final_grade": None,
        }
    ]

    return {
        "schema_version": "1.0",
        "analysis_id": analysis_id,
        "status": "draft",
        "generated_at_utc": generated_at,
        "assistant": {
            "name": "Exam Rubric Interpretation Assistant",
            "version": "1.0.0",
            "method": "deterministic rule-based analysis",
        },
        "rubric_fingerprint": fingerprint,
        "rubric": rubric,
        "summary": {
            "exam_id": exam.get("exam_id", ""),
            "exam_title": exam.get("title", ""),
            "criteria_count": len(criteria),
            "declared_total_points": declared_total,
            "criteria_total_points": points_total,
            "points_difference": points_difference,
            "declared_weight_total": (
                declared_weight_total(criteria) if any_declared_weight else None
            ),
            "computed_weight_total": computed_weight_total(criteria),
            "example_count": example_count,
            "missing_example_count": missing_example_count,
            "critical_flag_count": mismatches["critical_count"],
            "warning_flag_count": mismatches["warning_count"],
            "review_required": True,
            "final_grade": None,
        },
        "mismatches": mismatches,
        "explanations": explanations,
        "checklist": checklist,
        "review": {
            "status": "pending_human_review",
            "decision": None,
            "reviewer": None,
            "reviewed_at_utc": None,
            "note": "",
            "flag_codes": [],
            "approval_scope": "Explanatory drafts only; no final grade is authorized.",
            "final_grade": None,
        },
        "grading": {
            "final_grade": None,
            "grades_assigned": False,
            "human_review_required": True,
            "policy": GRADE_POLICY,
        },
        "history": history,
        "limitations": LIMITATIONS,
    }
