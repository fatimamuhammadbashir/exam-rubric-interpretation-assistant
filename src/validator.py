"""Deterministic rubric mismatch checks.

Validation never changes the rubric. It reports contradictions and missing
information so a human reviewer can correct the source document and re-run the
analysis.
"""

from __future__ import annotations

from typing import Any

from .config import load_config
from .criteria import (
    criteria_points_total,
    declared_weight_total,
    format_number,
    parse_number,
)

_CRITICAL = "critical"
_WARNING = "warning"


def validate_rubric(
    rubric: dict[str, Any],
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate a normalized rubric and return reviewable mismatch flags."""

    cfg = config or load_config()
    tolerance = float(cfg["validation"]["weight_tolerance_percent"])
    exam = rubric.get("exam", {})
    criteria = rubric.get("criteria", [])
    flags: list[dict[str, Any]] = []

    def add(
        code: str,
        severity: str,
        message: str,
        *,
        evidence: dict[str, Any] | None = None,
        scope: str | None = None,
        criterion: dict[str, Any] | None = None,
    ) -> None:
        resolved_scope = scope or ("criterion" if criterion is not None else "exam")
        flags.append(
            {
                "code": code,
                "severity": severity,
                "scope": resolved_scope,
                "criterion_id": criterion.get("criterion_id") if criterion else None,
                "criterion_index": criterion.get("index") if criterion else None,
                "message": message,
                "evidence": evidence or {},
                "requires_human_review": True,
            }
        )

    if not exam.get("exam_id"):
        add(
            "missing_exam_id",
            _WARNING,
            "The rubric has no exam ID, which makes later review harder to trace.",
        )
    if not exam.get("title"):
        add(
            "missing_exam_title",
            _WARNING,
            "The rubric has no exam title.",
        )
    if rubric.get("schema_version") != "1.0":
        add(
            "unsupported_schema_version",
            _WARNING,
            "The rubric schema version is not the supported 1.0 version.",
            evidence={"schema_version": rubric.get("schema_version")},
        )

    total_points = exam.get("total_points")
    total_valid = (
        isinstance(total_points, (int, float))
        and not isinstance(total_points, bool)
        and total_points > 0
    )
    if not total_valid:
        add(
            "invalid_total_points",
            _CRITICAL,
            "The exam total points must be a positive number.",
            evidence={"total_points": total_points},
        )

    if not criteria:
        add(
            "empty_rubric",
            _CRITICAL,
            "The rubric contains no criteria to interpret.",
        )
        return _summarize(flags, tolerance)

    points_total = criteria_points_total(criteria)
    if total_valid and abs(float(points_total) - float(total_points)) > 0.001:
        add(
            "total_points_mismatch",
            _CRITICAL,
            f"The exam declares {format_number(total_points)} points but the "
            f"criteria sum to {format_number(points_total)}.",
            evidence={
                "declared_total_points": total_points,
                "criteria_total_points": points_total,
            },
        )

    passing_points = exam.get("passing_points")
    if passing_points is not None:
        if (
            isinstance(passing_points, (int, float))
            and not isinstance(passing_points, bool)
            and (
                passing_points < 0
                or (total_valid and passing_points > total_points)
            )
        ):
            add(
                "passing_points_out_of_range",
                _WARNING,
                f"The passing threshold {format_number(passing_points)} is outside "
                "the valid point range.",
                evidence={
                    "passing_points": passing_points,
                    "total_points": total_points,
                },
            )

    declared_weights = [
        criterion
        for criterion in criteria
        if isinstance(criterion.get("declared_weight_percent"), (int, float))
        and not isinstance(criterion.get("declared_weight_percent"), bool)
    ]
    invalid_weight_criteria = [
        criterion
        for criterion in criteria
        if criterion.get("declared_weight_present")
        and not isinstance(criterion.get("declared_weight_percent"), (int, float))
    ]

    for criterion in invalid_weight_criteria:
        add(
            "invalid_weight_percent",
            _CRITICAL,
            "The declared weight is not a valid number.",
            evidence={"declared_weight": criterion.get("declared_weight_percent")},
            scope="criterion",
            criterion=criterion,
        )

    if declared_weights:
        complete_weights = len(declared_weights) == len(criteria)
        if not complete_weights:
            missing = [
                criterion["criterion_id"]
                for criterion in criteria
                if not isinstance(criterion.get("declared_weight_percent"), (int, float))
            ]
            add(
                "incomplete_weights",
                _WARNING,
                "Some criteria declare a weight and others do not.",
                evidence={"criteria_without_weight": missing},
            )

        if complete_weights:
            weight_total = declared_weight_total(criteria)
            if abs(float(weight_total) - 100.0) > tolerance:
                add(
                    "weight_sum_mismatch",
                    _CRITICAL,
                    f"Declared weights sum to {format_number(weight_total)}%, not 100%.",
                    evidence={
                        "declared_weight_total": weight_total,
                        "tolerance_percent": tolerance,
                    },
                )

            if total_valid:
                for criterion in declared_weights:
                    max_points = criterion.get("max_points")
                    weight = criterion.get("declared_weight_percent")
                    if (
                        not isinstance(max_points, (int, float))
                        or isinstance(max_points, bool)
                        or max_points <= 0
                    ):
                        continue
                    expected = float(max_points) / float(total_points) * 100
                    if abs(float(weight) - expected) > tolerance:
                        add(
                            "weight_points_mismatch",
                            _CRITICAL,
                            f"The declared weight {format_number(weight)}% does not match "
                            f"the points share ({format_number(round(expected, 4))}%).",
                            evidence={
                                "declared_weight_percent": weight,
                                "points_share_percent": round(expected, 4),
                                "max_points": max_points,
                                "total_points": total_points,
                            },
                            scope="criterion",
                            criterion=criterion,
                        )

    seen_ids: dict[str, dict[str, Any]] = {}
    seen_titles: dict[str, dict[str, Any]] = {}

    for criterion in criteria:
        criterion_id = criterion.get("criterion_id", "")
        title = criterion.get("title", "")
        description = criterion.get("description", "")
        max_points = criterion.get("max_points")

        if criterion.get("criterion_id_source") == "generated":
            add(
                "missing_criterion_id",
                _WARNING,
                f"Criterion {criterion.get('index')} has no explicit ID; "
                f"`{criterion_id}` was generated for display.",
                criterion=criterion,
            )

        if not title:
            add(
                "missing_criterion_title",
                _CRITICAL,
                "The criterion has no title.",
                criterion=criterion,
            )

        id_key = str(criterion_id).strip().casefold()
        if id_key in seen_ids:
            first = seen_ids[id_key]
            add(
                "duplicate_criterion_id",
                _CRITICAL,
                f"Criterion ID `{criterion_id}` is also used by criterion "
                f"{first.get('index')}.",
                evidence={"first_index": first.get("index")},
                criterion=criterion,
            )
        else:
            seen_ids[id_key] = criterion

        title_key = str(title).strip().casefold()
        if title_key:
            if title_key in seen_titles:
                first = seen_titles[title_key]
                add(
                    "duplicate_criterion_title",
                    _WARNING,
                    f"Criterion title `{title}` is also used by criterion "
                    f"{first.get('index')}.",
                    evidence={"first_index": first.get("index")},
                    criterion=criterion,
                )
            else:
                seen_titles[title_key] = criterion

        if not description:
            add(
                "missing_description",
                _CRITICAL,
                "The criterion has no description, so a faithful explanation "
                "cannot be drafted.",
                criterion=criterion,
            )

        points_valid = (
            isinstance(max_points, (int, float))
            and not isinstance(max_points, bool)
            and max_points > 0
        )
        if not points_valid:
            add(
                "invalid_criterion_points",
                _CRITICAL,
                "The criterion maximum points must be a positive number.",
                evidence={"max_points": max_points},
                criterion=criterion,
            )

        levels = criterion.get("levels", [])
        if not levels:
            add(
                "missing_levels",
                _WARNING,
                "The criterion has no scoring-level descriptors.",
                criterion=criterion,
            )
        else:
            seen_labels: dict[str, dict[str, Any]] = {}
            seen_level_points: dict[float, dict[str, Any]] = {}
            valid_level_count = 0
            has_full_credit = False

            for level in levels:
                label = level.get("label", "")
                level_points = level.get("points")
                descriptor = level.get("descriptor", "")
                label_key = str(label).strip().casefold()

                if label_key:
                    if label_key in seen_labels:
                        add(
                            "duplicate_level_label",
                            _WARNING,
                            f"Scoring level label `{label}` is repeated.",
                            evidence={"first_points": seen_labels[label_key].get("points")},
                            criterion=criterion,
                        )
                    else:
                        seen_labels[label_key] = level

                level_points_valid = (
                    isinstance(level_points, (int, float))
                    and not isinstance(level_points, bool)
                )
                if not level_points_valid:
                    add(
                        "invalid_level_points",
                        _CRITICAL,
                        f"Scoring level `{label or '(unnamed)'}` has no valid points.",
                        evidence={"points": level_points},
                        criterion=criterion,
                    )
                elif level_points < 0 or (
                    points_valid and level_points > max_points
                ):
                    add(
                        "level_points_out_of_range",
                        _CRITICAL,
                        f"Scoring level `{label or '(unnamed)'}` has "
                        f"{format_number(level_points)} points, outside the "
                        f"0-{format_number(max_points)} criterion range.",
                        evidence={"points": level_points, "max_points": max_points},
                        criterion=criterion,
                    )
                else:
                    valid_level_count += 1
                    point_key = float(level_points)
                    if point_key in seen_level_points:
                        add(
                            "duplicate_level_points",
                            _WARNING,
                            f"More than one scoring level uses "
                            f"{format_number(level_points)} points.",
                            evidence={"label": label},
                            criterion=criterion,
                        )
                    else:
                        seen_level_points[point_key] = level
                    if points_valid and abs(point_key - float(max_points)) <= 1e-9:
                        has_full_credit = True

                if not descriptor:
                    add(
                        "missing_level_descriptor",
                        _WARNING,
                        f"Scoring level `{label or '(unnamed)'}` has no descriptor.",
                        criterion=criterion,
                    )

            if valid_level_count and points_valid and not has_full_credit:
                add(
                    "no_full_credit_level",
                    _WARNING,
                    "No scoring level matches the criterion maximum points, so the "
                    "full-credit explanation cannot quote an exact descriptor.",
                    criterion=criterion,
                )

        if not criterion.get("examples"):
            add(
                "missing_example",
                _WARNING,
                "The criterion has no rubric-supplied example. The assistant will "
                "not invent one.",
                criterion=criterion,
            )

    return _summarize(flags, tolerance)


def _summarize(flags: list[dict[str, Any]], tolerance: float) -> dict[str, Any]:
    severity_rank = {_CRITICAL: 0, _WARNING: 1}
    scope_rank = {"exam": 0, "criterion": 1}
    flags.sort(
        key=lambda flag: (
            severity_rank.get(flag["severity"], 2),
            scope_rank.get(flag["scope"], 2),
            flag.get("criterion_index") or 0,
            flag["code"],
            flag["message"],
        )
    )
    critical_count = sum(1 for flag in flags if flag["severity"] == _CRITICAL)
    warning_count = sum(1 for flag in flags if flag["severity"] == _WARNING)
    codes = sorted({flag["code"] for flag in flags})
    return {
        "flags": flags,
        "critical_count": critical_count,
        "warning_count": warning_count,
        "total_count": len(flags),
        "flag_codes": codes,
        "has_critical": critical_count > 0,
        "approval_blocked": critical_count > 0,
        "requires_human_review": True,
        "weight_tolerance_percent": tolerance,
        "summary": (
            f"{critical_count} critical and {warning_count} warning"
            f"{'' if warning_count == 1 else 's'}."
        ),
    }
