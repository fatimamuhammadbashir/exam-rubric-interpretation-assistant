"""Application service for the browser app and local JSON API.

The service is a thin orchestration layer over the existing loader, analyzer,
validator, renderer, review gate, and storage helpers. It does not reimplement
or weaken any rubric logic. Analyses are always saved under the configured
runtime directory; reviews update the saved analysis and keep an audit copy in
the review directory.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .analysis import analyze_rubric
from .config import PROJECT_ROOT, load_config, resolve_config_path
from .errors import RubricParseError, StorageError
from .loader import load_rubric, load_rubric_text
from .render import render_analysis_markdown
from .review import review_analysis
from .storage import load_analysis, sanitize_filename, write_json
from .validator import validate_rubric

ANALYSIS_ID_RE = re.compile(r"^ANALYSIS-[A-Z0-9][A-Z0-9._-]{0,120}$")
DEFAULT_RUBRICS_DIR = PROJECT_ROOT / "data" / "rubrics"


class RubricService:
    """Deterministic analysis, storage, and review operations for a local app."""

    def __init__(
        self,
        config: dict[str, Any],
        *,
        analysis_dir: str | Path | None = None,
        review_dir: str | Path | None = None,
        rubrics_dir: str | Path | None = None,
    ) -> None:
        self.config = config
        self.analysis_dir = (
            Path(analysis_dir)
            if analysis_dir is not None
            else resolve_config_path(config, "analysis_dir")
        )
        self.review_dir = (
            Path(review_dir)
            if review_dir is not None
            else resolve_config_path(config, "review_dir")
        )
        self.rubrics_dir = Path(rubrics_dir) if rubrics_dir else DEFAULT_RUBRICS_DIR

    # ------------------------------------------------------------------
    # Rubric samples
    # ------------------------------------------------------------------

    def list_samples(self) -> list[dict[str, Any]]:
        samples: list[dict[str, Any]] = []
        for path in self._sample_paths():
            try:
                samples.append(self._sample_record(path))
            except Exception:
                # A malformed sample must not take down the whole API; the
                # engine will still report the error if it is analyzed directly.
                continue
        return samples

    def get_sample(self, sample_id: str) -> dict[str, Any]:
        for path in self._sample_paths():
            if path.name != sample_id:
                continue
            return self._sample_record(path, include_content=True)
        raise StorageError(f"Unknown sample rubric: {sample_id}", field="rubric_id")

    def _sample_paths(self) -> list[Path]:
        if not self.rubrics_dir.is_dir():
            return []
        allowed = set(self.config["input"]["allowed_extensions"])
        return [
            path
            for path in sorted(self.rubrics_dir.iterdir())
            if path.is_file() and path.suffix.casefold() in allowed
        ]

    def _sample_record(
        self, path: Path, *, include_content: bool = False
    ) -> dict[str, Any]:
        rubric = load_rubric(path, self.config)
        mismatches = validate_rubric(rubric, self.config)
        exam = rubric["exam"]
        record: dict[str, Any] = {
            "id": path.name,
            "filename": path.name,
            "format": rubric["source"]["format"],
            "exam_id": exam.get("exam_id", ""),
            "exam_title": exam.get("title", ""),
            "subject": exam.get("subject", ""),
            "grade_level": exam.get("grade_level", ""),
            "instructions": exam.get("instructions", ""),
            "criteria_count": len(rubric.get("criteria", [])),
            "declared_total_points": exam.get("total_points"),
            "critical_flag_count": mismatches["critical_count"],
            "warning_flag_count": mismatches["warning_count"],
            "approval_blocked": mismatches["approval_blocked"],
        }
        if include_content:
            try:
                record["content"] = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeError) as exc:
                raise StorageError(
                    f"Could not read sample rubric `{path.name}`: {exc}",
                    field="rubric_id",
                ) from exc
            record["rubric"] = rubric
        return record

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    def analyze_content(
        self,
        content: str,
        *,
        filename: str = "pasted-rubric.json",
    ) -> tuple[dict[str, Any], Path]:
        """Analyze pasted or sample content with the existing engine."""

        if not isinstance(content, str):
            raise RubricParseError("Rubric content must be text.", field="content")
        source_name = _source_basename(filename)
        source_format = Path(source_name).suffix.casefold().lstrip(".")
        if not source_format:
            raise RubricParseError(
                "A filename with a .json, .md, .markdown, or .txt extension is required.",
                field="filename",
            )
        rubric = load_rubric_text(
            content,
            source_name=source_name,
            source_format=source_format,
            config=self.config,
        )
        analysis = analyze_rubric(rubric, config=self.config)
        path = self._analysis_path(analysis["analysis_id"])
        write_json(path, analysis)
        return analysis, path

    def analysis_markdown(self, analysis: dict[str, Any]) -> str:
        return render_analysis_markdown(analysis)

    def saved_paths(self, analysis: dict[str, Any]) -> dict[str, str]:
        analysis_id = analysis["analysis_id"]
        saved = {"json": f"analyses/{analysis_id}.json"}
        if analysis.get("review", {}).get("status") != "pending_human_review":
            saved["review"] = f"reviews/{analysis_id}-review.json"
        return saved

    def list_analyses(self, limit: int = 50) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        if not self.analysis_dir.is_dir():
            return records
        for path in self.analysis_dir.glob("*.json"):
            if not path.is_file():
                continue
            try:
                analysis = load_analysis(path)
                records.append(self.analysis_summary(analysis))
            except StorageError:
                continue
        records.sort(
            key=lambda item: (
                item.get("generated_at_utc") or "",
                item.get("analysis_id") or "",
            ),
            reverse=True,
        )
        return records[:limit]

    def analysis_summary(self, analysis: dict[str, Any]) -> dict[str, Any]:
        rubric = analysis.get("rubric", {})
        exam = rubric.get("exam", {})
        summary = analysis.get("summary", {})
        mismatches = analysis.get("mismatches", {})
        explanations = analysis.get("explanations", {})
        checklist = analysis.get("checklist", {})
        review = analysis.get("review", {})
        return {
            "analysis_id": analysis.get("analysis_id", ""),
            "exam_id": exam.get("exam_id", ""),
            "exam_title": exam.get("title", ""),
            "subject": exam.get("subject", ""),
            "grade_level": exam.get("grade_level", ""),
            "source_name": rubric.get("source", {}).get("name", ""),
            "criteria_count": summary.get("criteria_count", 0),
            "declared_total_points": summary.get("declared_total_points"),
            "criteria_total_points": summary.get("criteria_total_points"),
            "critical_flag_count": summary.get("critical_flag_count", 0),
            "warning_flag_count": summary.get("warning_flag_count", 0),
            "approval_blocked": bool(mismatches.get("approval_blocked")),
            "draft_count": explanations.get("draft_count", 0),
            "checklist_total": checklist.get("counts", {}).get("total", 0),
            "checklist_checked": checklist.get("counts", {}).get("checked", 0),
            "review_status": review.get("status", "pending_human_review"),
            "review_decision": review.get("decision"),
            "reviewer": review.get("reviewer"),
            "reviewed_at_utc": review.get("reviewed_at_utc"),
            "generated_at_utc": analysis.get("generated_at_utc"),
            "status": analysis.get("status", "draft"),
        }

    def get_analysis(self, analysis_id: str) -> dict[str, Any]:
        path = self._existing_analysis_path(analysis_id)
        return load_analysis(path)

    def review_saved_analysis(
        self,
        analysis_id: str,
        *,
        reviewer: str,
        decision: str,
        note: str = "",
    ) -> dict[str, Any]:
        path = self._existing_analysis_path(analysis_id)
        analysis = load_analysis(path)
        reviewed = review_analysis(
            analysis,
            reviewer=reviewer,
            decision=decision,
            note=note,
            config=self.config,
        )
        write_json(path, reviewed)
        write_json(self._review_path(analysis_id), reviewed)
        return reviewed

    def counts(self) -> dict[str, int]:
        counts = {
            "saved_analyses": 0,
            "pending_reviews": 0,
            "approved_analyses": 0,
            "other_reviews": 0,
        }
        if not self.analysis_dir.is_dir():
            return counts
        for path in self.analysis_dir.glob("*.json"):
            if not path.is_file():
                continue
            try:
                analysis = load_analysis(path)
            except StorageError:
                continue
            counts["saved_analyses"] += 1
            status = analysis.get("review", {}).get("status", "pending_human_review")
            if status == "pending_human_review":
                counts["pending_reviews"] += 1
            elif status == "approved":
                counts["approved_analyses"] += 1
            else:
                counts["other_reviews"] += 1
        return counts

    # ------------------------------------------------------------------
    # Filesystem helpers
    # ------------------------------------------------------------------

    def _analysis_path(self, analysis_id: str) -> Path:
        stem = sanitize_filename(analysis_id, fallback="analysis")
        return self.analysis_dir / f"{stem}.json"

    def _review_path(self, analysis_id: str) -> Path:
        stem = sanitize_filename(analysis_id, fallback="analysis")
        return self.review_dir / f"{stem}-review.json"

    def _existing_analysis_path(self, analysis_id: str) -> Path:
        if not ANALYSIS_ID_RE.match(analysis_id):
            raise StorageError("Saved analysis not found.", field="analysis_id")
        path = self._analysis_path(analysis_id)
        if path.name != f"{analysis_id}.json" or not path.is_file():
            raise StorageError("Saved analysis not found.", field="analysis_id")
        return path


def _source_basename(value: str) -> str:
    if not isinstance(value, str):
        raise RubricParseError("Filename must be text.", field="filename")
    cleaned = value.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not cleaned:
        raise RubricParseError("Filename must not be empty.", field="filename")
    if len(cleaned) > 160:
        raise RubricParseError(
            "Filename must be 160 characters or fewer.", field="filename"
        )
    if any(ord(character) < 32 for character in cleaned):
        raise RubricParseError(
            "Filename must not contain control characters.", field="filename"
        )
    return cleaned


def build_service(
    *,
    store_root: str | Path | None = None,
    config_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
    rubrics_dir: str | Path | None = None,
) -> RubricService:
    active_config = config or load_config(config_path or PROJECT_ROOT / "config.json")
    analysis_dir = resolve_config_path(active_config, "analysis_dir", root=store_root)
    review_dir = resolve_config_path(active_config, "review_dir", root=store_root)
    return RubricService(
        active_config,
        analysis_dir=analysis_dir,
        review_dir=review_dir,
        rubrics_dir=rubrics_dir,
    )
