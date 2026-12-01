"""Extraction and normalization of rubric criteria.

The extractor keeps the rubric's own descriptions, level descriptors, points,
weights, and examples. It adds derived fields for analysis but does not repair
or reinterpret contradictory values.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from .errors import RubricParseError

_NUMBER_RE = re.compile(
    r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:\s*(?:points?|%))?$",
    re.IGNORECASE,
)


def parse_number(value: Any) -> int | float | None:
    """Parse a finite rubric number, preserving integers where possible.

    Numeric strings such as ``"30"``, ``"30 points"``, and ``"30%"`` are
    accepted so hand-written Markdown remains easy to author. Invalid values
    return ``None`` so validation can flag them instead of crashing.
    """

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            return None
        return int(value) if float(value).is_integer() else float(value)
    if isinstance(value, str):
        text = value.strip()
        if not _NUMBER_RE.fullmatch(text):
            return None
        number = float(re.sub(r"\s*(?:points?|%)\s*$", "", text, flags=re.IGNORECASE))
        if not math.isfinite(number):
            return None
        return int(number) if number.is_integer() else number
    return None


def format_number(value: int | float | None) -> str:
    """Format a number without a trailing ``.0``."""

    if value is None:
        return "not supplied"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value)


def normalize_text(value: Any, *, field: str) -> str:
    """Normalize a required text value while preserving its wording."""

    if value is None:
        return ""
    if not isinstance(value, str):
        raise RubricParseError(f"`{field}` must be text.", field=field)
    return re.sub(r"\s+", " ", value).strip()


def normalize_string_list(value: Any, *, field: str) -> list[str]:
    """Normalize a string or list of strings."""

    if value is None:
        return []
    values: list[Any]
    if isinstance(value, str):
        values = [value]
    elif isinstance(value, list):
        values = value
    else:
        raise RubricParseError(f"`{field}` must be text or a list of text.", field=field)

    result: list[str] = []
    for index, item in enumerate(values, start=1):
        if not isinstance(item, str):
            raise RubricParseError(
                f"`{field}[{index}]` must be text.", field=f"{field}[{index}]"
            )
        text = re.sub(r"\s+", " ", item).strip()
        if text:
            result.append(text)
    return result


def _normalize_levels(value: Any, *, field: str) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise RubricParseError(f"`{field}` must be a list.", field=field)

    levels: list[dict[str, Any]] = []
    for index, raw in enumerate(value, start=1):
        if not isinstance(raw, dict):
            raise RubricParseError(
                f"`{field}[{index}]` must be an object.", field=f"{field}[{index}]"
            )
        label = normalize_text(
            raw.get("label", raw.get("name")), field=f"{field}[{index}].label"
        )
        descriptor = normalize_text(
            raw.get("descriptor", raw.get("description")),
            field=f"{field}[{index}].descriptor",
        )
        raw_points = raw.get("points", raw.get("score"))
        levels.append(
            {
                "label": label,
                "points": parse_number(raw_points),
                "descriptor": descriptor,
            }
        )
    return levels


def _criterion_weight(
    declared: int | float | None,
    max_points: int | float | None,
    total_points: int | float | None,
) -> tuple[int | float | None, str]:
    if declared is not None:
        return declared, "declared"
    if (
        max_points is not None
        and total_points is not None
        and total_points > 0
    ):
        return round(float(max_points) / float(total_points) * 100, 4), "computed"
    return None, "unavailable"


def normalize_rubric(
    data: dict[str, Any],
    *,
    source_name: str = "",
    source_format: str = "",
) -> dict[str, Any]:
    """Convert a parsed rubric object into the internal extraction shape."""

    if not isinstance(data, dict):
        raise RubricParseError("Rubric root must be an object.", field="rubric")

    exam_data = data.get("exam")
    if exam_data is None:
        raise RubricParseError("Rubric must include an `exam` object.", field="exam")
    if not isinstance(exam_data, dict):
        raise RubricParseError("`exam` must be an object.", field="exam")

    criteria_data = data.get("criteria")
    if criteria_data is None:
        criteria_data = []
    if not isinstance(criteria_data, list):
        raise RubricParseError("`criteria` must be a list.", field="criteria")

    total_points = parse_number(exam_data.get("total_points"))
    exam = {
        "exam_id": normalize_text(
            exam_data.get("exam_id", exam_data.get("id")), field="exam.exam_id"
        ),
        "title": normalize_text(
            exam_data.get("title", exam_data.get("name")), field="exam.title"
        ),
        "subject": normalize_text(exam_data.get("subject"), field="exam.subject"),
        "grade_level": normalize_text(
            exam_data.get("grade_level"), field="exam.grade_level"
        ),
        "total_points": total_points,
        "passing_points": parse_number(exam_data.get("passing_points")),
        "instructions": normalize_text(
            exam_data.get("instructions"), field="exam.instructions"
        ),
        "source": normalize_text(exam_data.get("source"), field="exam.source"),
    }

    criteria: list[dict[str, Any]] = []
    for index, raw in enumerate(criteria_data, start=1):
        field = f"criteria[{index}]"
        if not isinstance(raw, dict):
            raise RubricParseError(f"`{field}` must be an object.", field=field)

        declared_id = normalize_text(
            raw.get("criterion_id", raw.get("id")), field=f"{field}.criterion_id"
        )
        criterion_id = declared_id or f"C{index}"
        title = normalize_text(
            raw.get("title", raw.get("name")), field=f"{field}.title"
        )
        description = normalize_text(
            raw.get("description"), field=f"{field}.description"
        )
        max_points = parse_number(raw.get("max_points", raw.get("points")))
        declared_weight_present = (
            "weight_percent" in raw or "weight" in raw
        )
        declared_weight = parse_number(
            raw.get("weight_percent", raw.get("weight"))
        )
        weight_percent, weight_source = _criterion_weight(
            declared_weight, max_points, total_points
        )
        computed_weight = _criterion_weight(None, max_points, total_points)[0]

        levels = _normalize_levels(
            raw.get("levels", raw.get("scoring_levels")),
            field=f"{field}.levels",
        )
        examples = normalize_string_list(
            raw.get("examples", raw.get("example")), field=f"{field}.examples"
        )
        common_errors = normalize_string_list(
            raw.get("common_errors", raw.get("common_mistakes")),
            field=f"{field}.common_errors",
        )

        criteria.append(
            {
                "index": index,
                "criterion_id": criterion_id,
                "criterion_id_source": "declared" if declared_id else "generated",
                "title": title,
                "description": description,
                "max_points": max_points,
                "declared_weight_present": declared_weight_present,
                "declared_weight_percent": declared_weight,
                "computed_weight_percent": computed_weight,
                "weight_percent": weight_percent,
                "weight_source": weight_source,
                "levels": levels,
                "examples": examples,
                "common_errors": common_errors,
            }
        )

    source = {
        "name": source_name,
        "format": source_format,
    }
    schema_version = normalize_text(
        data.get("schema_version", "1.0"), field="schema_version"
    ) or "1.0"
    return {
        "schema_version": schema_version,
        "exam": exam,
        "criteria": criteria,
        "source": source,
    }


def criteria_points_total(criteria: list[dict[str, Any]]) -> int | float:
    """Sum valid criterion point values. Invalid values contribute zero."""

    total: int | float = 0
    for criterion in criteria:
        points = criterion.get("max_points")
        if isinstance(points, (int, float)) and not isinstance(points, bool):
            total += points
    return int(total) if float(total).is_integer() else total


def declared_weight_total(criteria: list[dict[str, Any]]) -> int | float:
    total: int | float = 0
    for criterion in criteria:
        weight = criterion.get("declared_weight_percent")
        if isinstance(weight, (int, float)) and not isinstance(weight, bool):
            total += weight
    return int(total) if float(total).is_integer() else total


def computed_weight_total(criteria: list[dict[str, Any]]) -> int | float:
    total: int | float = 0
    for criterion in criteria:
        weight = criterion.get("computed_weight_percent")
        if isinstance(weight, (int, float)) and not isinstance(weight, bool):
            total += weight
    return round(total, 4)


def rubric_fingerprint(rubric: dict[str, Any]) -> str:
    """Return a deterministic content fingerprint for traceability."""

    canonical = {
        "exam": rubric.get("exam", {}),
        "criteria": rubric.get("criteria", []),
    }
    payload = json.dumps(
        canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
