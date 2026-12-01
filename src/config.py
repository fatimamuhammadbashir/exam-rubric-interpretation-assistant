"""Application configuration and path resolution."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from .errors import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_CONFIG: dict[str, Any] = {
    "version": "1.0",
    "input": {
        "allowed_extensions": [".json", ".md", ".markdown", ".txt"],
        "max_file_bytes": 200000,
    },
    "validation": {
        "weight_tolerance_percent": 0.1,
    },
    "storage": {
        "analysis_dir": "var/analyses",
        "review_dir": "var/reviews",
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate configuration, merging over safe defaults."""

    config = deepcopy(DEFAULT_CONFIG)
    if path is not None:
        config_path = Path(path)
        if not config_path.is_file():
            raise ConfigError(
                f"Configuration file not found: {config_path}", field="config"
            )
        try:
            payload = json.loads(config_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigError(
                f"Configuration file is not valid UTF-8 JSON: {exc}", field="config"
            ) from exc
        if not isinstance(payload, dict):
            raise ConfigError("Configuration root must be a JSON object.", field="config")
        config = _deep_merge(config, payload)

    _validate_config(config)
    return config


def _validate_config(config: dict[str, Any]) -> None:
    input_config = config.get("input")
    if not isinstance(input_config, dict):
        raise ConfigError("`input` must be an object.", field="input")

    extensions = input_config.get("allowed_extensions")
    if not isinstance(extensions, list) or not extensions:
        raise ConfigError(
            "`input.allowed_extensions` must be a non-empty list.",
            field="input.allowed_extensions",
        )
    cleaned: list[str] = []
    for extension in extensions:
        if not isinstance(extension, str) or not extension.startswith("."):
            raise ConfigError(
                "Every allowed extension must be a string beginning with a dot.",
                field="input.allowed_extensions",
            )
        cleaned.append(extension.casefold())
    input_config["allowed_extensions"] = cleaned

    max_bytes = input_config.get("max_file_bytes")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ConfigError(
            "`input.max_file_bytes` must be a positive integer.",
            field="input.max_file_bytes",
        )

    validation = config.get("validation")
    if not isinstance(validation, dict):
        raise ConfigError("`validation` must be an object.", field="validation")
    tolerance = validation.get("weight_tolerance_percent")
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or tolerance < 0
    ):
        raise ConfigError(
            "`validation.weight_tolerance_percent` must be a non-negative number.",
            field="validation.weight_tolerance_percent",
        )
    validation["weight_tolerance_percent"] = float(tolerance)

    storage = config.get("storage")
    if not isinstance(storage, dict):
        raise ConfigError("`storage` must be an object.", field="storage")
    for key in ("analysis_dir", "review_dir"):
        value = storage.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigError(
                f"`storage.{key}` must be a non-empty path string.", field=f"storage.{key}"
            )


def resolve_config_path(
    config: dict[str, Any], key: str, *, root: str | Path | None = None
) -> Path:
    """Resolve a configured storage directory against the project or given root."""

    raw = config["storage"][key]
    path = Path(raw)
    if path.is_absolute():
        return path
    base = Path(root) if root is not None else PROJECT_ROOT
    return (base / path).resolve()
