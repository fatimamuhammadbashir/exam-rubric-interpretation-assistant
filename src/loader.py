"""Rubric upload/loading for JSON and structured Markdown or text files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import load_config
from .criteria import normalize_rubric
from .errors import RubricParseError

_EXAM_KEYS = {
    "exam id": "exam_id",
    "id": "exam_id",
    "exam title": "title",
    "title": "title",
    "subject": "subject",
    "grade level": "grade_level",
    "grade": "grade_level",
    "total points": "total_points",
    "total": "total_points",
    "passing points": "passing_points",
    "passing": "passing_points",
    "instructions": "instructions",
    "source": "source",
}

_CRITERION_KEYS = {
    "criterion id": "criterion_id",
    "id": "criterion_id",
    "max points": "max_points",
    "points": "max_points",
    "points possible": "max_points",
    "weight percent": "weight_percent",
    "weight": "weight_percent",
    "weight %": "weight_percent",
    "description": "description",
    "example": "examples",
    "examples": "examples",
    "common error": "common_errors",
    "common errors": "common_errors",
    "common mistake": "common_errors",
    "common mistakes": "common_errors",
}

_KEY_RE = re.compile(r"^(?P<key>[A-Za-z][A-Za-z0-9 %/_-]{0,48}):\s*(?P<value>.*)$")
_LEVEL_RE = re.compile(
    r"^(?P<label>.+?)\s*"
    r"(?:\((?P<paren>[0-9]+(?:\.[0-9]+)?)\s*(?:points?)?\)"
    r"|\|\s*(?P<pipe>[0-9]+(?:\.[0-9]+)?)\s*\|)"
    r"\s*:?\s*(?P<descriptor>.*)$",
    re.IGNORECASE,
)


def load_rubric(
    path: str | Path,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load a rubric file and return normalized extraction data."""

    cfg = config or load_config()
    rubric_path = Path(path)
    if not rubric_path.is_file():
        raise RubricParseError(
            f"Rubric file not found: {rubric_path}", field="rubric_file"
        )

    extension = rubric_path.suffix.casefold()
    allowed = cfg["input"]["allowed_extensions"]
    if extension not in allowed:
        raise RubricParseError(
            f"Unsupported rubric format `{extension or '(none)'}`. "
            f"Allowed extensions: {', '.join(allowed)}.",
            field="rubric_file",
        )

    try:
        size = rubric_path.stat().st_size
    except OSError as exc:
        raise RubricParseError(
            f"Could not inspect rubric file: {exc}", field="rubric_file"
        ) from exc
    if size > cfg["input"]["max_file_bytes"]:
        raise RubricParseError(
            f"Rubric file is larger than the {cfg['input']['max_file_bytes']}-byte limit.",
            field="rubric_file",
        )

    try:
        raw = rubric_path.read_bytes()
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise RubricParseError(
            f"Rubric file must be readable UTF-8 text: {exc}", field="rubric_file"
        ) from exc

    return load_rubric_text(
        text,
        source_name=rubric_path.name,
        source_format=extension.lstrip("."),
        config=cfg,
    )


def load_rubric_text(
    text: str,
    *,
    source_name: str = "pasted-rubric",
    source_format: str = "json",
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load rubric content supplied by the browser instead of a file path.

    The same extension, size, UTF-8, parsing, and normalization rules as
    :func:`load_rubric` apply. Nothing about the extracted rubric is repaired.
    """

    if not isinstance(text, str):
        raise RubricParseError("Rubric content must be text.", field="rubric_file")
    cfg = config or load_config()
    try:
        size = len(text.encode("utf-8"))
    except UnicodeError as exc:
        raise RubricParseError(
            f"Rubric content must be valid UTF-8 text: {exc}", field="rubric_file"
        ) from exc
    if size > cfg["input"]["max_file_bytes"]:
        raise RubricParseError(
            f"Rubric content is larger than the "
            f"{cfg['input']['max_file_bytes']}-byte limit.",
            field="rubric_file",
        )

    normalized_format = str(source_format).casefold().lstrip(".")
    extension = f".{normalized_format}"
    allowed = cfg["input"]["allowed_extensions"]
    if extension not in allowed:
        raise RubricParseError(
            f"Unsupported rubric format `{extension}`. "
            f"Allowed extensions: {', '.join(allowed)}.",
            field="rubric_file",
        )

    if text.startswith("\ufeff"):
        text = text[1:]
    if normalized_format == "json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RubricParseError(
                f"Rubric JSON is invalid at line {exc.lineno}, column {exc.colno}: "
                f"{exc.msg}",
                field="rubric_file",
            ) from exc
    else:
        data = parse_markdown_rubric(text)

    return normalize_rubric(
        data,
        source_name=source_name,
        source_format=normalized_format,
    )


def parse_markdown_rubric(text: str) -> dict[str, Any]:
    """Parse the documented structured Markdown/plain-text rubric format.

    Criteria are level-two headings. Metadata and criterion fields use
    ``Label: value`` lines. Scoring levels are bullet lines under a level-three
    heading, written as ``- Label (points): descriptor`` or
    ``- Label | points | descriptor``.
    """

    exam: dict[str, Any] = {
        "exam_id": "",
        "title": "",
        "subject": "",
        "grade_level": "",
        "total_points": None,
        "passing_points": None,
        "instructions": "",
        "source": "",
    }
    criteria: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    mode: str | None = None
    last_field: str | None = None

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("### "):
            heading = line[4:].strip().casefold()
            if "level" in heading or "scor" in heading:
                mode = "levels"
            elif "example" in heading:
                mode = "examples"
            elif "common" in heading:
                mode = "common_errors"
            else:
                mode = None
            last_field = None
            continue

        if line.startswith("## "):
            title = line[3:].strip()
            if title.casefold().startswith("criterion:"):
                title = title.split(":", 1)[1].strip()
            current = {
                "criterion_id": "",
                "title": title,
                "description": "",
                "max_points": None,
                "weight_percent": None,
                "levels": [],
                "examples": [],
                "common_errors": [],
            }
            criteria.append(current)
            mode = None
            last_field = None
            continue

        if line.startswith("# "):
            exam["title"] = line[2:].strip()
            mode = None
            last_field = None
            continue

        if mode == "levels":
            if current is None:
                raise RubricParseError(
                    f"Line {line_number}: scoring levels appeared before a criterion.",
                    field="rubric_file",
                )
            level = _parse_level_line(line, line_number)
            current["levels"].append(level)
            continue

        key_match = _KEY_RE.match(line)
        if key_match:
            key = re.sub(r"\s+", " ", key_match.group("key")).strip().casefold()
            value = key_match.group("value").strip()
            mapping = _CRITERION_KEYS if current is not None else _EXAM_KEYS
            field = mapping.get(key)
            if field is None:
                mode = None
                last_field = None
                continue
            target = current if current is not None else exam
            if field in {"examples", "common_errors"}:
                if value:
                    target[field].append(value)
                    mode = None
                else:
                    mode = field
                last_field = None
            else:
                target[field] = value
                last_field = field
                mode = None
            continue

        if mode in {"examples", "common_errors"}:
            if current is None:
                raise RubricParseError(
                    f"Line {line_number}: examples appeared before a criterion.",
                    field="rubric_file",
                )
            item = line[2:].strip() if line.startswith(("- ", "* ")) else line
            if item:
                current[mode].append(item)
            continue

        if last_field in {"description", "instructions"}:
            target = current if current is not None else exam
            previous = target.get(last_field, "")
            target[last_field] = re.sub(
                r"\s+", " ", f"{previous} {line}".strip()
            )
            continue

    return {
        "schema_version": "1.0",
        "exam": exam,
        "criteria": criteria,
    }


def _parse_level_line(line: str, line_number: int) -> dict[str, Any]:
    text = line[2:].strip() if line.startswith(("- ", "* ")) else line
    match = _LEVEL_RE.match(text)
    if match is None:
        raise RubricParseError(
            f"Line {line_number}: scoring level must look like "
            "`- Exemplary (30): descriptor` or `- Exemplary | 30 | descriptor`.",
            field="rubric_file",
        )
    raw_points = match.group("paren") or match.group("pipe")
    number = float(raw_points)
    points: int | float = int(number) if number.is_integer() else number
    return {
        "label": match.group("label").strip(),
        "points": points,
        "descriptor": match.group("descriptor").strip(),
    }
