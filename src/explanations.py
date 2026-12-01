"""Draft student-facing explanations from rubric evidence only.

The drafter deliberately quotes and frames existing rubric content. It does
not invent examples, add requirements, change point values, or assign grades.
"""

from __future__ import annotations

from typing import Any

from .config import load_config
from .criteria import format_number

GRADE_POLICY = (
    "This assistant interprets rubrics and drafts explanations only. It does "
    "not score student work or assign final grades. A qualified human reviewer "
    "must evaluate student work against the approved rubric."
)

RULE_NOTE = (
    "This draft uses only the rubric's own description, level descriptors, "
    "examples, and common errors. It does not add requirements or change the "
    "scoring rules."
)


def draft_explanations(
    rubric: dict[str, Any],
    mismatches: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build one explanation draft per criterion."""

    cfg = config or load_config()
    tolerance = float(cfg["validation"]["weight_tolerance_percent"])
    flags_by_criterion: dict[int, list[str]] = {}
    for flag in mismatches.get("flags", []):
        index = flag.get("criterion_index")
        if isinstance(index, int):
            flags_by_criterion.setdefault(index, []).append(flag["code"])

    drafts = [
        _draft_for_criterion(criterion, flags_by_criterion.get(criterion["index"], []), tolerance)
        for criterion in rubric.get("criteria", [])
    ]
    return {
        "status": "draft",
        "human_review_required": True,
        "approved_for_use": False,
        "final_grade": None,
        "grade_assigned": False,
        "policy": GRADE_POLICY,
        "draft_count": len(drafts),
        "drafts": drafts,
    }


def _draft_for_criterion(
    criterion: dict[str, Any],
    flag_codes: list[str],
    tolerance: float,
) -> dict[str, Any]:
    max_points = criterion.get("max_points")
    declared_weight = criterion.get("declared_weight_percent")
    computed_weight = criterion.get("computed_weight_percent")
    description = criterion.get("description", "")
    examples = list(criterion.get("examples", []))
    common_errors = list(criterion.get("common_errors", []))
    levels = [
        {
            "label": level.get("label", ""),
            "points": level.get("points"),
            "descriptor": level.get("descriptor", ""),
        }
        for level in criterion.get("levels", [])
    ]

    full_credit = _select_full_credit(criterion)
    weight_line = _weight_line(declared_weight, computed_weight, tolerance)
    points_label = (
        f"{format_number(max_points)} points"
        if isinstance(max_points, (int, float))
        else "points not supplied"
    )

    if description:
        description_text = description
    else:
        description_text = (
            "No description was supplied. A reviewer must add the rubric wording "
            "before this draft can be used."
        )

    if full_credit["status"] == "exact":
        full_credit_text = (
            f"{full_credit['label']} ({format_number(full_credit['points'])} points): "
            f"{full_credit['descriptor'] or 'No descriptor was supplied.'}"
        )
    elif full_credit["status"] == "closest":
        full_credit_text = (
            f"No level matches the full point value. The closest level is "
            f"{full_credit['label']} at {format_number(full_credit['points'])} points: "
            f"{full_credit['descriptor'] or 'No descriptor was supplied.'} "
            "A reviewer must resolve the missing full-credit descriptor."
        )
    else:
        full_credit_text = (
            "No scoring-level descriptor was supplied. A reviewer must add one "
            "before this draft can be used."
        )

    if examples:
        example_text = "\n".join(f"- {example}" for example in examples)
    else:
        example_text = (
            "- No example was supplied in the rubric. The assistant does not invent "
            "examples; a reviewer must add or approve one."
        )

    if levels:
        levels_text = "\n".join(
            f"- **{level['label'] or '(unnamed)'} "
            f"({format_number(level['points'])} points):** "
            f"{level['descriptor'] or 'No descriptor was supplied.'}"
            for level in levels
        )
    else:
        levels_text = (
            "- No scoring levels were supplied. A reviewer must add them before this "
            "draft can be used."
        )

    markdown_lines = [
        "**DRAFT — HUMAN REVIEW REQUIRED. No grade has been assigned.**",
        "",
        f"**Criterion {criterion['criterion_id']}: {criterion.get('title') or '(untitled)'} — {points_label}**",
        f"Weight: {weight_line}",
        "",
        f"**What the rubric asks:** {description_text}",
        "",
        f"**Full-credit descriptor:** {full_credit_text}",
        "",
        "**Scoring levels from the rubric:**",
        levels_text,
        "",
        "**Rubric-supplied examples:**",
        example_text,
    ]
    if common_errors:
        markdown_lines.extend(
            [
                "",
                "**Common errors named in the rubric:**",
                "\n".join(f"- {error}" for error in common_errors),
            ]
        )
    markdown_lines.extend(["", f"*Rule note: {RULE_NOTE}*"])

    return {
        "draft_id": f"EXP-{criterion['index']:02d}",
        "criterion_id": criterion["criterion_id"],
        "criterion_index": criterion["index"],
        "criterion_title": criterion.get("title", ""),
        "status": "draft",
        "human_review_required": True,
        "approved_for_use": False,
        "final_grade": None,
        "grade_assigned": False,
        "points": max_points,
        "declared_weight_percent": declared_weight,
        "computed_weight_percent": computed_weight,
        "weight_note": weight_line,
        "rubric_description": description,
        "teaching_summary": f"This criterion asks you to: {description_text}",
        "full_credit_level": full_credit,
        "scoring_levels": levels,
        "examples": examples,
        "example_status": "supplied" if examples else "missing",
        "common_errors": common_errors,
        "review_flag_codes": sorted(set(flag_codes)),
        "rule_note": RULE_NOTE,
        "source_integrity": {
            "points": max_points,
            "declared_weight_percent": declared_weight,
            "computed_weight_percent": computed_weight,
            "level_count": len(criterion.get("levels", [])),
            "example_count": len(examples),
        },
        "student_explanation_markdown": "\n".join(markdown_lines),
    }


def _select_full_credit(criterion: dict[str, Any]) -> dict[str, Any]:
    max_points = criterion.get("max_points")
    valid_levels = [
        level
        for level in criterion.get("levels", [])
        if isinstance(level.get("points"), (int, float))
        and not isinstance(level.get("points"), bool)
        and level["points"] >= 0
    ]
    if not valid_levels:
        return {
            "status": "missing",
            "label": None,
            "points": None,
            "descriptor": None,
        }

    if isinstance(max_points, (int, float)) and not isinstance(max_points, bool):
        exact = [
            level
            for level in valid_levels
            if abs(float(level["points"]) - float(max_points)) <= 1e-9
        ]
        if exact:
            level = exact[0]
            return {
                "status": "exact",
                "label": level.get("label", ""),
                "points": level["points"],
                "descriptor": level.get("descriptor", ""),
            }

    closest = max(valid_levels, key=lambda level: float(level["points"]))
    return {
        "status": "closest",
        "label": closest.get("label", ""),
        "points": closest["points"],
        "descriptor": closest.get("descriptor", ""),
    }


def _weight_line(
    declared: int | float | None,
    computed: int | float | None,
    tolerance: float,
) -> str:
    if declared is not None and computed is not None:
        if abs(float(declared) - float(computed)) > tolerance:
            return (
                f"declared {format_number(declared)}%, but points share is "
                f"{format_number(computed)}%. A reviewer must resolve this mismatch."
            )
        return f"{format_number(declared)}%."
    if declared is not None:
        return f"declared {format_number(declared)}%."
    if computed is not None:
        return (
            f"not declared; computed points share is {format_number(computed)}%."
        )
    return "not available."
