"""Atomic local storage for analysis, review, and Markdown files."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from .config import resolve_config_path
from .errors import StorageError


def sanitize_filename(value: str, *, fallback: str = "record") -> str:
    """Return a safe single-segment file name stem."""

    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", str(value)).strip("-._")
    return cleaned or fallback


def atomic_write_text(path: str | Path, text: str) -> Path:
    """Write UTF-8 text atomically, creating parent directories as needed."""

    destination = Path(path)
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_name = tempfile.mkstemp(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            text=False,
        )
        try:
            with os.fdopen(
                file_descriptor, "w", encoding="utf-8", newline="\n"
            ) as handle:
                handle.write(text)
            os.replace(temporary_name, destination)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        raise StorageError(
            f"Could not write file `{destination}`: {exc}", field="output"
        ) from exc
    return destination


def write_json(path: str | Path, payload: Any) -> Path:
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return atomic_write_text(path, text)


def write_markdown(path: str | Path, text: str) -> Path:
    if not text.endswith("\n"):
        text += "\n"
    return atomic_write_text(path, text)


def read_json(path: str | Path) -> Any:
    source = Path(path)
    if not source.is_file():
        raise StorageError(f"File not found: {source}", field="input")
    try:
        return json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise StorageError(
            f"Could not read valid UTF-8 JSON from `{source}`: {exc}", field="input"
        ) from exc


def load_analysis(path: str | Path) -> dict[str, Any]:
    payload = read_json(path)
    if not isinstance(payload, dict):
        raise StorageError("Analysis file root must be an object.", field="input")
    required = ("analysis_id", "rubric", "mismatches", "explanations", "review")
    missing = [key for key in required if key not in payload]
    if missing:
        raise StorageError(
            "Analysis file is missing: " + ", ".join(missing), field="input"
        )
    return payload


def default_analysis_path(
    analysis: dict[str, Any],
    config: dict[str, Any],
    *,
    root: str | Path | None = None,
) -> Path:
    directory = resolve_config_path(config, "analysis_dir", root=root)
    stem = sanitize_filename(analysis.get("analysis_id", "analysis"))
    return directory / f"{stem}.json"


def default_review_path(
    analysis: dict[str, Any],
    config: dict[str, Any],
    *,
    root: str | Path | None = None,
) -> Path:
    directory = resolve_config_path(config, "review_dir", root=root)
    stem = sanitize_filename(analysis.get("analysis_id", "analysis"))
    return directory / f"{stem}-review.json"
