"""Reviewer checklist generation.

Checklist items are intentionally unchecked. Generating the list does not
complete human review, and no item is auto-approved by the assistant.
"""

from __future__ import annotations

from typing import Any

from .criteria import criteria_points_total, declared_weight_total, format_number


def build_checklist(
    rubric: dict[str, Any],
    mismatches: dict[str, Any],
    explanations: dict[str, Any],
) -> dict[str, Any]:
    """Build a criterion-by-criterion reviewer checklist."""

    exam = rubric.get("exam", {})
    criteria = rubric.get("criteria", [])
    flags = mismatches.get("flags", [])
    flags_by_criterion: dict[int, list[dict[str, Any]]] = {}
    for flag in flags:
        index = flag.get("criterion_index")
        if isinstance(index, int):
            flags_by_criterion.setdefault(index, []).append(flag)

    codes = {flag["code"] for flag in flags}
    items: list[dict[str, Any]] = []

    def add_item(
        scope: str,
        action: str,
        evidence: str,
        *,
        status: str = "verify",
        criterion: dict[str, Any] | None = None,
        flag_codes: list[str] | None = None,
    ) -> None:
        items.append(
            {
                "item_id": f"CHK-{len(items) + 1:02d}",
                "scope": scope,
                "criterion_id": criterion.get("criterion_id") if criterion else None,
                "criterion_index": criterion.get("index") if criterion else None,
                "action": action,
                "evidence": evidence,
                "status": status,
                "checked": False,
                "reviewer": None,
                "note": "",
                "flag_codes": sorted(set(flag_codes or [])),
            }
        )

    total_points = exam.get("total_points")
    points_total = criteria_points_total(criteria)
    total_codes = sorted(
        code for code in codes if code in {"invalid_total_points", "total_points_mismatch"}
    )
    add_item(
        "exam",
        "Confirm that the declared exam total equals the sum of criterion points.",
        f"Declared total: {format_number(total_points)}; criteria sum: "
        f"{format_number(points_total)}.",
        status="action_required" if total_codes else "verify",
        flag_codes=total_codes,
    )

    any_weight = any(criterion.get("declared_weight_present") for criterion in criteria)
    weight_codes = sorted(
        code
        for code in codes
        if code
        in {
            "invalid_weight_percent",
            "incomplete_weights",
            "weight_sum_mismatch",
            "weight_points_mismatch",
        }
    )
    if any_weight:
        weight_evidence = (
            f"Declared weight total: {format_number(declared_weight_total(criteria))}%."
        )
        weight_status = "action_required" if weight_codes else "verify"
    else:
        weight_evidence = (
            "No weights were declared. Point shares are computed for information "
            "only and do not alter the rubric."
        )
        weight_status = "verify"
    add_item(
        "exam",
        "Confirm that declared weights sum to 100% and agree with point values.",
        weight_evidence,
        status=weight_status,
        flag_codes=weight_codes,
    )

    missing_examples = [
        criterion["criterion_id"]
        for criterion in criteria
        if not criterion.get("examples")
    ]
    add_item(
        "exam",
        "Confirm that every criterion has a rubric-supplied example.",
        (
            f"Criteria without examples: {', '.join(missing_examples)}."
            if missing_examples
            else "Every criterion has at least one rubric-supplied example."
        ),
        status="action_required" if missing_examples else "verify",
        flag_codes=["missing_example"] if missing_examples else [],
    )

    add_item(
        "exam",
        "Review every mismatch flag and either correct the source rubric or "
        "document why it is intentional.",
        (
            f"{mismatches.get('critical_count', 0)} critical and "
            f"{mismatches.get('warning_count', 0)} warning flag(s): "
            f"{', '.join(mismatches.get('flag_codes', [])) or 'none'}."
        ),
        status="action_required" if flags else "verify",
        flag_codes=mismatches.get("flag_codes", []),
    )

    add_item(
        "exam",
        "Confirm that every explanation is labeled DRAFT and contains no final grade.",
        "The assistant assigns no grade. Review the wording, not a score.",
        status="verify",
    )
    add_item(
        "exam",
        "Confirm that a qualified human reviewer approves the drafts before "
        "classroom or student use.",
        "Checklist generation does not count as review or approval.",
        status="verify",
    )

    for criterion in criteria:
        index = criterion["index"]
        criterion_flags = flags_by_criterion.get(index, [])
        criterion_codes = sorted({flag["code"] for flag in criterion_flags})

        points_codes = sorted(
            code
            for code in criterion_codes
            if code
            in {
                "invalid_criterion_points",
                "invalid_weight_percent",
                "weight_points_mismatch",
                "invalid_level_points",
                "level_points_out_of_range",
            }
        )
        add_item(
            "criterion",
            "Confirm the criterion points, declared weight, and scoring-level "
            "point values are internally consistent.",
            f"Points: {format_number(criterion.get('max_points'))}; "
            f"declared weight: "
            f"{format_number(criterion.get('declared_weight_percent'))}%.",
            status="action_required" if points_codes else "verify",
            criterion=criterion,
            flag_codes=points_codes,
        )

        description_codes = ["missing_description"] if "missing_description" in criterion_codes else []
        add_item(
            "criterion",
            "Read the explanation summary against the rubric description and confirm "
            "that no requirement was added, removed, or reworded into a different rule.",
            f"Rubric description: {criterion.get('description') or '(missing)'}",
            status="action_required" if description_codes else "verify",
            criterion=criterion,
            flag_codes=description_codes,
        )

        example_codes = ["missing_example"] if "missing_example" in criterion_codes else []
        if criterion.get("examples"):
            example_evidence = (
                f"{len(criterion['examples'])} rubric example(s) supplied; confirm each "
                "illustrates the stated descriptor."
            )
        else:
            example_evidence = (
                "No rubric example was supplied. The draft contains a placeholder and "
                "must not be used until a reviewer adds or approves an example."
            )
        add_item(
            "criterion",
            "Confirm the example demonstrates the criterion without implying extra rules.",
            example_evidence,
            status="action_required" if example_codes else "verify",
            criterion=criterion,
            flag_codes=example_codes,
        )

        level_codes = sorted(
            code
            for code in criterion_codes
            if code
            in {
                "missing_levels",
                "no_full_credit_level",
                "invalid_level_points",
                "level_points_out_of_range",
                "missing_level_descriptor",
                "duplicate_level_points",
                "duplicate_level_label",
            }
        )
        add_item(
            "criterion",
            "Confirm the full-credit descriptor matches the criterion maximum points "
            "and that level wording is accurate.",
            (
                f"Levels: {len(criterion.get('levels', []))}; "
                f"maximum points: {format_number(criterion.get('max_points'))}."
            ),
            status="action_required" if level_codes else "verify",
            criterion=criterion,
            flag_codes=level_codes,
        )

    action_count = sum(1 for item in items if item["status"] == "action_required")
    return {
        "status": "pending_human_review",
        "instructions": (
            "A qualified human reviewer must check every item. Generating this "
            "checklist does not complete the review."
        ),
        "review_gate": (
            "Critical rubric mismatches block approval. All explanation drafts "
            "remain drafts until a named human reviewer approves them. No final "
            "grade is assigned by this assistant."
        ),
        "approval_blocked": bool(mismatches.get("has_critical")),
        "reviewer": None,
        "reviewed_at_utc": None,
        "counts": {
            "total": len(items),
            "action_required": action_count,
            "verify": len(items) - action_count,
            "checked": 0,
        },
        "items": items,
    }
