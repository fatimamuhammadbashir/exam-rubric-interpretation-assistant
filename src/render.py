"""Markdown rendering for CLI output, reports, and the demo."""

from __future__ import annotations

from typing import Any

from .criteria import format_number


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def _weight(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{format_number(value)}%"
    return "—"


def render_extract_markdown(
    rubric: dict[str, Any], *, heading_level: int = 1
) -> str:
    exam = rubric.get("exam", {})
    criteria = rubric.get("criteria", [])
    level = min(max(int(heading_level), 1), 5)
    heading = "#" * level
    criterion_heading = "#" * (level + 1)
    lines = [
        f"{heading} Rubric Criteria: {exam.get('title') or 'Untitled rubric'}",
        "",
        f"- **Exam ID:** {exam.get('exam_id') or 'not supplied'}",
        f"- **Subject:** {exam.get('subject') or 'not supplied'}",
        f"- **Grade level:** {exam.get('grade_level') or 'not supplied'}",
        f"- **Declared total:** {format_number(exam.get('total_points'))} points",
        f"- **Source:** {rubric.get('source', {}).get('name') or 'not supplied'} "
        f"({rubric.get('source', {}).get('format') or 'unknown'} format)",
        "",
        "Extraction preserves the rubric's own points, weights, descriptions, "
        "levels, and examples. It does not repair contradictions.",
        "",
        "| # | ID | Criterion | Points | Declared weight | Computed share | Levels | Examples |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for criterion in criteria:
        lines.append(
            "| {index} | {cid} | {title} | {points} | {weight} | {computed} | "
            "{levels} | {examples} |".format(
                index=criterion.get("index"),
                cid=_cell(criterion.get("criterion_id", "")),
                title=_cell(criterion.get("title") or "(untitled)"),
                points=format_number(criterion.get("max_points")),
                weight=_weight(criterion.get("declared_weight_percent")),
                computed=_weight(criterion.get("computed_weight_percent")),
                levels=len(criterion.get("levels", [])),
                examples=len(criterion.get("examples", [])),
            )
        )

    for criterion in criteria:
        lines.extend(
            [
                "",
                f"{criterion_heading} {criterion.get('criterion_id')} — "
                f"{criterion.get('title') or '(untitled)'}",
                "",
                f"**Description:** {criterion.get('description') or '(missing)'}",
                "",
                f"**Points:** {format_number(criterion.get('max_points'))}",
                "",
                f"**Declared weight:** "
                f"{_weight(criterion.get('declared_weight_percent'))}",
                "",
                f"**Computed points share:** "
                f"{_weight(criterion.get('computed_weight_percent'))}",
            ]
        )
        if criterion.get("examples"):
            lines.extend(["", "**Rubric examples:**"])
            lines.extend(f"- {example}" for example in criterion["examples"])
        else:
            lines.extend(["", "**Rubric examples:** none supplied."])
        if criterion.get("common_errors"):
            lines.extend(["", "**Common errors named in the rubric:**"])
            lines.extend(f"- {error}" for error in criterion["common_errors"])
    return "\n".join(lines).rstrip() + "\n"


def render_flags_markdown(mismatches: dict[str, Any]) -> str:
    flags = mismatches.get("flags", [])
    lines = [
        "## Rubric Mismatches",
        "",
        f"**Summary:** {mismatches.get('summary', 'No validation summary available.')}",
        "",
    ]
    if not flags:
        lines.extend(
            [
                "No rubric mismatches were detected by the structural and arithmetic checks.",
                "",
                "> Human review is still required for every explanation draft.",
            ]
        )
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "| Severity | Code | Scope | Finding |",
            "| --- | --- | --- | --- |",
        ]
    )
    for flag in flags:
        scope = flag.get("scope", "exam")
        if flag.get("criterion_id"):
            scope = f"{scope} {flag['criterion_id']}"
        lines.append(
            f"| {_cell(flag.get('severity'))} | {_cell(flag.get('code'))} | "
            f"{_cell(scope)} | {_cell(flag.get('message'))} |"
        )
    lines.extend(
        [
            "",
            f"> {mismatches.get('critical_count', 0)} critical flag(s) and "
            f"{mismatches.get('warning_count', 0)} warning(s). "
            "Critical flags block draft approval until the source rubric is corrected "
            "and re-analyzed.",
        ]
    )
    return "\n".join(lines) + "\n"


def render_explanations_markdown(explanations: dict[str, Any]) -> str:
    lines = [
        "## Explanation Drafts — Human Review Required",
        "",
        f"> {explanations.get('policy', '')}",
        "",
        f"**Status:** {explanations.get('status', 'draft')}. "
        f"**Final grade:** not assigned.",
        "",
    ]
    for draft in explanations.get("drafts", []):
        lines.extend(
            [
                f"### {draft.get('draft_id')} · {draft.get('criterion_id')} — "
                f"{draft.get('criterion_title') or '(untitled)'}",
                "",
                draft.get("student_explanation_markdown", ""),
                "",
            ]
        )
        if draft.get("review_flag_codes"):
            lines.extend(
                [
                    f"*Review flags for this criterion: "
                    f"{', '.join(draft['review_flag_codes'])}.*",
                    "",
                ]
            )
    return "\n".join(lines).rstrip() + "\n"


def render_checklist_markdown(checklist: dict[str, Any]) -> str:
    counts = checklist.get("counts", {})
    lines = [
        "## Reviewer Checklist",
        "",
        f"> {checklist.get('instructions', '')}",
        "",
        f"**Status:** {checklist.get('status', 'pending_human_review')} · "
        f"**Total items:** {counts.get('total', 0)} · "
        f"**Action required:** {counts.get('action_required', 0)} · "
        f"**Checked:** {counts.get('checked', 0)}",
        "",
    ]
    for item in checklist.get("items", []):
        marker = "x" if item.get("checked") else " "
        scope = item.get("scope", "exam")
        if item.get("criterion_id"):
            scope = f"{scope} {item['criterion_id']}"
        lines.append(
            f"- [{marker}] **{item.get('item_id')}** [{item.get('status')}] "
            f"({scope}) {item.get('action')}"
        )
        lines.append(f"  - Evidence: {item.get('evidence')}")
        if item.get("flag_codes"):
            lines.append(f"  - Flags: {', '.join(item['flag_codes'])}")
    lines.extend(
        [
            "",
            f"> {checklist.get('review_gate', '')}",
        ]
    )
    return "\n".join(lines) + "\n"


def render_review_markdown(analysis: dict[str, Any]) -> str:
    review = analysis.get("review", {})
    grading = analysis.get("grading", {})
    status = review.get("status", "pending_human_review")
    lines = ["## Human Review", ""]
    if status == "pending_human_review":
        lines.extend(
            [
                "**Status:** pending human review.",
                "",
                "No reviewer has approved these drafts. No final grade has been assigned.",
                "",
                f"> {grading.get('policy', '')}",
            ]
        )
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            f"- **Decision:** {review.get('decision')}",
            f"- **Reviewer:** {review.get('reviewer')}",
            f"- **Reviewed at:** {review.get('reviewed_at_utc')}",
            f"- **Review status:** {status}",
            f"- **Approval scope:** {review.get('approval_scope')}",
            f"- **Final grade:** not assigned",
        ]
    )
    if review.get("note"):
        lines.append(f"- **Note:** {review['note']}")
    if review.get("acknowledged_warning_codes"):
        lines.append(
            f"- **Acknowledged warnings:** "
            f"{', '.join(review['acknowledged_warning_codes'])}"
        )
    lines.extend(["", f"> {grading.get('policy', '')}"])
    return "\n".join(lines) + "\n"


def render_analysis_markdown(analysis: dict[str, Any]) -> str:
    summary = analysis.get("summary", {})
    exam = analysis.get("rubric", {}).get("exam", {})
    lines = [
        f"# Rubric Analysis: {exam.get('title') or 'Untitled rubric'}",
        "",
        f"- **Analysis ID:** {analysis.get('analysis_id')}",
        f"- **Generated:** {analysis.get('generated_at_utc')}",
        f"- **Rubric fingerprint:** `{analysis.get('rubric_fingerprint')}`",
        f"- **Source:** {analysis.get('rubric', {}).get('source', {}).get('name')}",
        f"- **Review status:** {analysis.get('status')}",
        "",
        "> **No final grade is assigned.** This report interprets the rubric and "
        "prepares draft explanations. A qualified human reviewer must evaluate "
        "student work and make any grading decision.",
        "",
        "## Summary",
        "",
        f"| Criterion count | Declared points | Criteria points | Critical flags | Warnings |",
        f"| ---: | ---: | ---: | ---: | ---: |",
        f"| {summary.get('criteria_count', 0)} | "
        f"{format_number(summary.get('declared_total_points'))} | "
        f"{format_number(summary.get('criteria_total_points'))} | "
        f"{summary.get('critical_flag_count', 0)} | "
        f"{summary.get('warning_flag_count', 0)} |",
        "",
        render_extract_markdown(analysis.get("rubric", {}), heading_level=2),
        render_flags_markdown(analysis.get("mismatches", {})),
        render_explanations_markdown(analysis.get("explanations", {})),
        render_checklist_markdown(analysis.get("checklist", {})),
        render_review_markdown(analysis),
        "## Limitations",
        "",
    ]
    lines.extend(f"- {limitation}" for limitation in analysis.get("limitations", []))
    return "\n".join(lines).rstrip() + "\n"
