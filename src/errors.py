"""Application error types with stable machine-readable codes."""

from __future__ import annotations

from typing import Any


class RubricAssistantError(Exception):
    """Base class for expected, user-facing failures."""

    code = "rubric_assistant_error"

    def __init__(
        self,
        message: str,
        *,
        field: str | None = None,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.field = field
        self.code = code or self.code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"error": self.code, "message": self.message}
        if self.field:
            payload["field"] = self.field
        if self.details:
            payload["details"] = self.details
        return payload


class RubricParseError(RubricAssistantError):
    """The rubric file could not be read or structurally parsed."""

    code = "rubric_parse_error"


class ConfigError(RubricAssistantError):
    """The configuration file is missing or invalid."""

    code = "config_error"


class StorageError(RubricAssistantError):
    """A local analysis or review file could not be read or written."""

    code = "storage_error"


class ReviewError(RubricAssistantError):
    """A human-review action is invalid or blocked by the review gate."""

    code = "review_error"
