"""Run a deterministic end-to-end demonstration of rubric interpretation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.analysis import analyze_rubric
from src.config import load_config
from src.criteria import format_number
from src.errors import ReviewError
from src.loader import load_rubric
from src.review import review_analysis

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs" / "demo_transcript.md"
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def build_transcript() -> str:
    lines: list[str] = []

    def emit(text: str = "") -> None:
        lines.append(text)

    config = load_config()

    emit("Exam Rubric Interpretation Assistant - Demo")
    emit("=" * 47)
    emit("Deterministic rubric extraction, draft explanations and human review.")
    emit()

    rubric = load_rubric(ROOT / "data" / "rubrics" / "sample_rubric.json", config)
    analysis = analyze_rubric(rubric, config=config, now=FIXED_NOW)
    summary = analysis["summary"]

    emit("1. Upload and extract the rubric")
    emit("-" * 47)
    emit(
        f"Source: {rubric['source']['name']} ({rubric['source']['format']} format)"
    )
    emit(f"Exam: {rubric['exam']['exam_id']} - {rubric['exam']['title']}")
    emit(
        f"Criteria: {summary['criteria_count']} | "
        f"Points: {format_number(summary['declared_total_points'])} declared / "
        f"{format_number(summary['criteria_total_points'])} criteria total | "
        f"Declared weights: {format_number(summary['declared_weight_total'])}%"
    )
    for criterion in rubric["criteria"]:
        emit(
            f"  {criterion['criterion_id']}: {criterion['title']} - "
            f"{format_number(criterion['max_points'])} points, "
            f"{format_number(criterion['declared_weight_percent'])}%"
        )
    emit()

    emit("2. Validate the clean rubric")
    emit("-" * 47)
    emit(
        f"Flags: {analysis['mismatches']['critical_count']} critical, "
        f"{analysis['mismatches']['warning_count']} warning(s)."
    )
    emit("Structural and arithmetic checks found no mismatch.")
    emit()

    emit("3. Draft explanation with rubric-supplied examples")
    emit("-" * 47)
    first_draft = analysis["explanations"]["drafts"][0]
    emit(first_draft["student_explanation_markdown"])
    emit()

    emit("4. Reviewer checklist")
    emit("-" * 47)
    checklist = analysis["checklist"]
    emit(
        f"Items: {checklist['counts']['total']} | "
        f"To verify: {checklist['counts']['verify']} | "
        f"Action required: {checklist['counts']['action_required']} | "
        f"Checked: {checklist['counts']['checked']}"
    )
    emit("The checklist starts unchecked; generating it does not complete review.")
    emit()

    mismatch_rubric = load_rubric(
        ROOT / "data" / "rubrics" / "mismatch_rubric.json", config
    )
    mismatch_analysis = analyze_rubric(
        mismatch_rubric, config=config, now=FIXED_NOW
    )

    emit("5. Flag mismatches in a second rubric")
    emit("-" * 47)
    emit(
        f"Source: {mismatch_rubric['source']['name']} | "
        f"{mismatch_analysis['mismatches']['critical_count']} critical, "
        f"{mismatch_analysis['mismatches']['warning_count']} warning(s)"
    )
    for flag in mismatch_analysis["mismatches"]["flags"]:
        scope = flag["scope"]
        if flag.get("criterion_id"):
            scope += f" {flag['criterion_id']}"
        emit(f"  [{flag['severity']}] {flag['code']} ({scope}): {flag['message']}")
    emit("The mismatched rubric remains a draft and cannot be approved as-is.")
    emit()

    emit("6. Human review gate")
    emit("-" * 47)
    reviewed = review_analysis(
        analysis,
        reviewer="Dr. Maya Chen",
        decision="approved",
        note="Checked points, weights, descriptors and examples against the department copy.",
        now=FIXED_NOW,
    )
    emit(f"Reviewer: {reviewed['review']['reviewer']}")
    emit(f"Decision: {reviewed['review']['decision']}")
    emit(f"Review status: {reviewed['review']['status']}")
    emit(f"Explanation status: {reviewed['explanations']['status']}")
    emit(f"Checklist items checked: {reviewed['checklist']['counts']['checked']}")
    emit(f"Final grade: {reviewed['grading']['final_grade']} (not assigned)")
    emit()

    emit("7. Approval is blocked when critical mismatches remain")
    emit("-" * 47)
    try:
        review_analysis(
            mismatch_analysis,
            reviewer="Dr. Maya Chen",
            decision="approved",
            note="Attempting approval for demonstration purposes.",
            now=FIXED_NOW,
        )
        emit("Unexpected: mismatched rubric was approved.")
    except ReviewError as exc:
        emit(f"Blocked: {exc.message}")
    emit()

    emit("8. Safety check")
    emit("-" * 47)
    emit("- No student work was scored.")
    emit("- No final grade was assigned before or after human review.")
    emit("- Examples came from the rubric; none were invented.")
    emit("- The source rubric must be corrected or updated before re-analysis.")
    emit("- All processing was local and used only the Python standard library.")

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    transcript = build_transcript()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(transcript, encoding="utf-8", newline="\n")
    print(transcript, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
