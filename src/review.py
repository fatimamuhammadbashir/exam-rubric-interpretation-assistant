"""Human-review gate for explanation drafts.

Approval applies only to the explanatory wording. Even after approval the
analysis contains no final grade and no grade may be inferred from it.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from .config import load_config
from .criteria import rubric_fingerprint
from .errors import ReviewError
from .time_utils import utc_timestamp
from .validator import validate_rubric

_DECISIONS = {
    "approved": "approved",
    "changes_requested": "changes_requested",
    "rejected": "rejected",
}


def review_analysis(
    analysis: dict[str, Any],
    *,
    reviewer: str,
    decision: str,
    note: str = "",
    now: datetime | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Record a human decision and enforce the approval gate.

    Critical rubric mismatches block approval. Warnings may be approved only
    with a note acknowledging them. No decision assigns a final grade.

    The stored rubric is revalidated before review so an edited analysis cannot
    hide critical flags or stale validation results.
    """

    if not isinstance(analysis, dict):
        raise ReviewError("Analysis must be an object.", field="analysis")

    reviewer_name = _validate_reviewer(reviewer)
    note_text = _validate_note(note)
    if not isinstance(decision, str) or decision not in _DECISIONS:
        raise ReviewError(
            "Decision must be one of: approved, changes_requested, rejected.",
            field="decision",
        )

    required_sections = (
        "rubric",
        "mismatches",
        "explanations",
        "checklist",
        "review",
        "grading",
    )
    missing = [
        section
        for section in required_sections
        if not isinstance(analysis.get(section), dict)
    ]
    if missing:
        raise ReviewError(
            "Analysis is missing required sections: " + ", ".join(missing),
            field="analysis",
        )
    if not analysis.get("rubric_fingerprint"):
        raise ReviewError(
            "Analysis is missing a rubric fingerprint.", field="analysis"
        )

    recomputed = validate_rubric(analysis["rubric"], config or load_config())
    stored_codes = sorted(analysis["mismatches"].get("flag_codes", []))
    if (
        analysis["mismatches"].get("critical_count") != recomputed["critical_count"]
        or analysis["mismatches"].get("warning_count") != recomputed["warning_count"]
        or stored_codes != recomputed["flag_codes"]
    ):
        raise ReviewError(
            "Stored analysis is stale or has been edited. Re-run analyze before review.",
            field="analysis",
        )
    if analysis["rubric_fingerprint"] != rubric_fingerprint(analysis["rubric"]):
        raise ReviewError(
            "Stored analysis fingerprint does not match its rubric. Re-run analyze before review.",
            field="analysis",
        )

    current_status = analysis["review"].get("status")
    if current_status != "pending_human_review":
        raise ReviewError(
            f"Analysis has already been reviewed with status `{current_status}`.",
            field="review.status",
        )

    critical_count = int(analysis["mismatches"].get("critical_count", 0))
    warning_count = int(analysis["mismatches"].get("warning_count", 0))
    flag_codes = list(analysis["mismatches"].get("flag_codes", []))

    if decision == "approved" and critical_count > 0:
        raise ReviewError(
            f"Approval blocked: {critical_count} critical rubric mismatch"
            f"{'' if critical_count == 1 else 'es'} must be resolved and the rubric "
            f"re-analyzed. Codes: {', '.join(flag_codes) or 'unknown'}.",
            field="decision",
            details={"critical_count": critical_count, "flag_codes": flag_codes},
        )
    if decision == "approved" and warning_count > 0 and not note_text:
        raise ReviewError(
            f"Approval with {warning_count} open warning"
            f"{'' if warning_count == 1 else 's'} requires a reviewer note "
            "acknowledging the warnings.",
            field="note",
            details={"warning_count": warning_count, "flag_codes": flag_codes},
        )
    if decision != "approved" and not note_text:
        raise ReviewError(
            "A note is required when requesting changes or rejecting drafts.",
            field="note",
        )

    reviewed = deepcopy(analysis)
    reviewed_at = utc_timestamp(now)
    status = _DECISIONS[decision]
    approved = decision == "approved"

    reviewed["status"] = (
        "approved_for_use" if approved else (
            "revision_required" if decision == "changes_requested" else "rejected"
        )
    )
    reviewed["review"] = {
        "status": status,
        "decision": decision,
        "reviewer": reviewer_name,
        "reviewed_at_utc": reviewed_at,
        "note": note_text,
        "critical_flag_count": critical_count,
        "warning_flag_count": warning_count,
        "flag_codes": flag_codes,
        "acknowledged_warning_codes": (
            sorted(set(flag_codes)) if approved and warning_count > 0 else []
        ),
        "approval_scope": "Explanatory drafts only; no final grade is authorized.",
        "final_grade": None,
    }
    reviewed["review_required"] = not approved
    reviewed["summary"]["review_required"] = not approved
    reviewed["summary"]["final_grade"] = None

    explanation_status = (
        "approved_for_use"
        if approved
        else ("revision_required" if decision == "changes_requested" else "rejected")
    )
    reviewed["explanations"]["status"] = explanation_status
    reviewed["explanations"]["approved_for_use"] = approved
    reviewed["explanations"]["human_review_required"] = not approved
    reviewed["explanations"]["approved_by"] = reviewer_name if approved else None
    reviewed["explanations"]["approved_at_utc"] = reviewed_at if approved else None
    reviewed["explanations"]["final_grade"] = None

    checklist = reviewed["checklist"]
    checklist["status"] = status
    checklist["reviewer"] = reviewer_name
    checklist["reviewed_at_utc"] = reviewed_at
    if approved:
        for item in checklist.get("items", []):
            item["checked"] = True
            item["reviewer"] = reviewer_name
        checklist["counts"]["checked"] = len(checklist.get("items", []))

    reviewed["grading"]["final_grade"] = None
    reviewed["grading"]["grades_assigned"] = False
    reviewed["grading"]["human_review_required"] = True

    history = reviewed.setdefault("history", [])
    history.append(
        {
            "timestamp_utc": reviewed_at,
            "action": "human_review",
            "actor": reviewer_name,
            "decision": decision,
            "review_status": status,
            "note": note_text,
            "final_grade": None,
        }
    )
    return reviewed


def _validate_reviewer(reviewer: Any) -> str:
    if not isinstance(reviewer, str):
        raise ReviewError("Reviewer name must be text.", field="reviewer")
    name = reviewer.strip()
    if len(name) < 2 or len(name) > 80:
        raise ReviewError(
            "Reviewer name must be between 2 and 80 characters.", field="reviewer"
        )
    if any(ord(character) < 32 for character in name):
        raise ReviewError(
            "Reviewer name must not contain control characters.", field="reviewer"
        )
    return name


def _validate_note(note: Any) -> str:
    if note is None:
        return ""
    if not isinstance(note, str):
        raise ReviewError("Review note must be text.", field="note")
    text = note.strip()
    if len(text) > 1000:
        raise ReviewError(
            "Review note must be 1000 characters or fewer.", field="note"
        )
    if "\x00" in text:
        raise ReviewError("Review note must not contain null characters.", field="note")
    return text
