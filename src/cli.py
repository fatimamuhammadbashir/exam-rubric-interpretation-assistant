"""Command line interface for the exam rubric interpretation assistant."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .analysis import analyze_rubric
from .checklist import build_checklist
from .config import load_config
from .criteria import criteria_points_total, format_number
from .errors import RubricAssistantError
from .explanations import draft_explanations
from .loader import load_rubric
from .render import (
    render_analysis_markdown,
    render_checklist_markdown,
    render_explanations_markdown,
    render_extract_markdown,
    render_flags_markdown,
)
from .review import review_analysis
from .storage import (
    default_analysis_path,
    default_review_path,
    load_analysis,
    write_json,
    write_markdown,
)
from .validator import validate_rubric


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rubrics",
        description=(
            "Extract exam rubric criteria, draft explanations, generate a reviewer "
            "checklist, and flag rubric mismatches. No final grades are assigned."
        ),
    )
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="Path to a JSON config file.")
    common.add_argument(
        "--root",
        help="Override the runtime directory for saved analysis and review files.",
    )
    common.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    extract = subparsers.add_parser(
        "extract",
        parents=[common],
        help="Upload a rubric and show extracted criteria.",
    )
    extract.add_argument("rubric_file", help="Path to a .json, .md, .markdown, or .txt rubric.")

    flags = subparsers.add_parser(
        "flags",
        parents=[common],
        help="Validate a rubric and show mismatch flags.",
    )
    flags.add_argument("rubric_file", help="Path to a rubric file.")

    explain = subparsers.add_parser(
        "explain",
        parents=[common],
        help="Draft student-facing explanations from rubric evidence.",
    )
    explain.add_argument("rubric_file", help="Path to a rubric file.")
    explain.add_argument("--out", help="Optional path for a Markdown draft file.")

    checklist = subparsers.add_parser(
        "checklist",
        parents=[common],
        help="Generate the human reviewer checklist.",
    )
    checklist.add_argument("rubric_file", help="Path to a rubric file.")
    checklist.add_argument("--out", help="Optional path for a Markdown checklist file.")

    analyze = subparsers.add_parser(
        "analyze",
        parents=[common],
        help="Run extraction, validation, explanations, and the checklist together.",
    )
    analyze.add_argument("rubric_file", help="Path to a rubric file.")
    analyze.add_argument("--out", help="Path for the analysis JSON file.")
    analyze.add_argument("--markdown", help="Optional path for a full Markdown report.")
    analyze.add_argument(
        "--no-save",
        action="store_true",
        help="Do not write the default analysis JSON file.",
    )

    review = subparsers.add_parser(
        "review",
        parents=[common],
        help="Record a human review decision on an analysis file.",
    )
    review.add_argument("analysis_file", help="Path to a saved analysis JSON file.")
    review.add_argument("--reviewer", required=True, help="Reviewer name.")
    review.add_argument(
        "--decision",
        required=True,
        choices=("approved", "changes_requested", "rejected"),
        help="Human review decision.",
    )
    review.add_argument("--note", default="", help="Review note or rationale.")
    review.add_argument("--out", help="Path for the reviewed analysis JSON file.")
    review.add_argument(
        "--no-save",
        action="store_true",
        help="Do not write the default reviewed analysis JSON file.",
    )

    serve_ui = subparsers.add_parser(
        "serve-ui",
        parents=[common],
        help="Run the Rubric Lens browser app and local JSON API.",
    )
    serve_ui.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface for the local server (default: 127.0.0.1).",
    )
    serve_ui.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for the local server (default: 8000).",
    )
    serve_ui.add_argument(
        "--static-dir",
        help="Path to the built frontend directory (default: frontend/dist).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except RubricAssistantError as exc:
        if getattr(args, "json", False):
            print(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error [{exc.code}]: {exc.message}", file=sys.stderr)
            if exc.field:
                print(f"Field: {exc.field}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0


def _dispatch(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    root = Path(args.root) if args.root else None

    if args.command == "serve-ui":
        from .service import build_service
        from .web_server import run_web_server

        service = build_service(store_root=root, config=config)
        return run_web_server(
            service,
            host=args.host,
            port=args.port,
            static_dir=args.static_dir,
        )

    if args.command == "extract":
        rubric = load_rubric(args.rubric_file, config)
        if args.json:
            _print_json(
                {
                    "source": rubric["source"],
                    "exam": rubric["exam"],
                    "criteria": rubric["criteria"],
                    "criteria_total_points": criteria_points_total(rubric["criteria"]),
                }
            )
        else:
            _print_markdown(render_extract_markdown(rubric))
        return 0

    if args.command == "flags":
        rubric = load_rubric(args.rubric_file, config)
        mismatches = validate_rubric(rubric, config)
        if args.json:
            _print_json(mismatches)
        else:
            _print_markdown(render_flags_markdown(mismatches))
        return 1 if mismatches["has_critical"] else 0

    if args.command == "explain":
        rubric = load_rubric(args.rubric_file, config)
        mismatches = validate_rubric(rubric, config)
        explanations = draft_explanations(rubric, mismatches, config)
        if args.out:
            write_markdown(args.out, render_explanations_markdown(explanations))
        if args.json:
            _print_json(explanations)
        else:
            _print_markdown(render_explanations_markdown(explanations))
        if args.out and not args.json:
            print(f"Saved: {Path(args.out)}")
        return 0

    if args.command == "checklist":
        rubric = load_rubric(args.rubric_file, config)
        mismatches = validate_rubric(rubric, config)
        explanations = draft_explanations(rubric, mismatches, config)
        checklist = build_checklist(rubric, mismatches, explanations)
        if args.out:
            write_markdown(args.out, render_checklist_markdown(checklist))
        if args.json:
            _print_json(checklist)
        else:
            _print_markdown(render_checklist_markdown(checklist))
        if args.out and not args.json:
            print(f"Saved: {Path(args.out)}")
        return 0

    if args.command == "analyze":
        rubric = load_rubric(args.rubric_file, config)
        analysis = analyze_rubric(rubric, config=config)
        output_path: Path | None = None
        if args.out:
            output_path = Path(args.out)
        elif not args.no_save:
            output_path = default_analysis_path(analysis, config, root=root)
        if output_path is not None:
            write_json(output_path, analysis)
        if args.markdown:
            write_markdown(args.markdown, render_analysis_markdown(analysis))

        if args.json:
            _print_json(analysis)
        else:
            _print_analysis_summary(analysis, output_path, args.markdown)
        return 0

    if args.command == "review":
        analysis = load_analysis(args.analysis_file)
        reviewed = review_analysis(
            analysis,
            reviewer=args.reviewer,
            decision=args.decision,
            note=args.note,
            config=config,
        )
        output_path: Path | None = None
        if args.out:
            output_path = Path(args.out)
        elif not args.no_save:
            output_path = default_review_path(reviewed, config, root=root)
        if output_path is not None:
            write_json(output_path, reviewed)
        if args.json:
            _print_json(reviewed)
        else:
            _print_review_summary(reviewed, output_path)
        return 0

    raise RubricAssistantError(f"Unknown command: {args.command}")


def _print_analysis_summary(
    analysis: dict[str, Any],
    output_path: Path | None,
    markdown_path: str | None,
) -> None:
    summary = analysis["summary"]
    lines = [
        f"Exam: {summary.get('exam_title') or 'Untitled rubric'}",
        f"Analysis ID: {analysis['analysis_id']}",
        f"Criteria: {summary['criteria_count']}",
        f"Points: declared {format_number(summary['declared_total_points'])}, "
        f"criteria total {format_number(summary['criteria_total_points'])}",
        f"Flags: {summary['critical_flag_count']} critical, "
        f"{summary['warning_flag_count']} warning(s)",
        f"Drafts: {analysis['explanations']['draft_count']} "
        "(all pending human review)",
        f"Checklist: {analysis['checklist']['counts']['total']} item(s)",
        "Final grade: not assigned",
    ]
    if analysis["mismatches"]["has_critical"]:
        lines.append("Approval: blocked until critical mismatches are corrected")
    else:
        lines.append("Approval: available only through named human review")
    if output_path:
        lines.append(f"Saved: {output_path}")
    if markdown_path:
        lines.append(f"Markdown: {markdown_path}")
    print("\n".join(lines))


def _print_review_summary(reviewed: dict[str, Any], output_path: Path | None) -> None:
    review = reviewed["review"]
    lines = [
        f"Review recorded: {review['status']}",
        f"Reviewer: {review['reviewer']}",
        f"Decision: {review['decision']}",
        f"Final grade: not assigned",
        f"Explanation status: {reviewed['explanations']['status']}",
    ]
    if review.get("note"):
        lines.append(f"Note: {review['note']}")
    if output_path:
        lines.append(f"Saved: {output_path}")
    print("\n".join(lines))


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _print_markdown(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
