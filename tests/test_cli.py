"""End-to-end CLI tests using subprocesses."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from tests.helpers import PROJECT_ROOT, TempProjectCase, sample_payload


class CliTests(TempProjectCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run(
            [
                sys.executable,
                "-B",
                "-X",
                "utf8",
                str(PROJECT_ROOT / "rubrics.py"),
                *args,
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            env=environment,
        )

    def test_help_exits_zero(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("No final grades are assigned", result.stdout)

    def test_module_entry_point_help(self) -> None:
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-m", "src", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_extract_json(self) -> None:
        result = self.run_cli(
            "extract", "data/rubrics/sample_rubric.json", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["exam"]["exam_id"], "BIO-101-MID")
        self.assertEqual(len(payload["criteria"]), 4)
        self.assertEqual(payload["criteria_total_points"], 100)

    def test_extract_markdown(self) -> None:
        result = self.run_cli("extract", "data/rubrics/sample_rubric.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Persuasive Essay", result.stdout)
        self.assertIn("| 1 | E1 |", result.stdout)

    def test_flags_clean_exits_zero(self) -> None:
        result = self.run_cli(
            "flags", "data/rubrics/sample_rubric.json", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["critical_count"], 0)
        self.assertEqual(payload["warning_count"], 0)

    def test_flags_mismatch_exits_one(self) -> None:
        result = self.run_cli(
            "flags", "data/rubrics/mismatch_rubric.json", "--json"
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["has_critical"])
        self.assertIn("total_points_mismatch", payload["flag_codes"])

    def test_analyze_json_writes_and_reports_no_grade(self) -> None:
        output = self.tmp / "analysis.json"
        result = self.run_cli(
            "analyze",
            "data/rubrics/sample_rubric.json",
            "--json",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["review"]["status"], "pending_human_review")
        self.assertIsNone(payload["grading"]["final_grade"])
        self.assertTrue(output.is_file())
        self.assertEqual(json.loads(output.read_text(encoding="utf-8")), payload)

    def test_analyze_human_summary_and_markdown_report(self) -> None:
        output = self.tmp / "analysis.json"
        report = self.tmp / "report.md"
        result = self.run_cli(
            "analyze",
            "data/rubrics/sample_rubric.json",
            "--out",
            str(output),
            "--markdown",
            str(report),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Final grade: not assigned", result.stdout)
        self.assertIn("Saved:", result.stdout)
        markdown = report.read_text(encoding="utf-8")
        self.assertIn("# Rubric Analysis:", markdown)
        self.assertIn("No final grade is assigned", markdown)

    def test_analyze_no_save(self) -> None:
        root = self.tmp / "runtime"
        result = self.run_cli(
            "analyze",
            "data/rubrics/sample_rubric.json",
            "--no-save",
            "--root",
            str(root),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((root / "var").exists())

    def test_analyze_default_output_uses_root(self) -> None:
        root = self.tmp / "runtime"
        result = self.run_cli(
            "analyze",
            "data/rubrics/sample_rubric.json",
            "--root",
            str(root),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        files = list((root / "var" / "analyses").glob("*.json"))
        self.assertEqual(len(files), 1)
        self.assertIn("Saved:", result.stdout)

    def test_analyze_critical_rubric_still_returns_analysis(self) -> None:
        output = self.tmp / "mismatch-analysis.json"
        result = self.run_cli(
            "analyze",
            "data/rubrics/mismatch_rubric.json",
            "--json",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["mismatches"]["has_critical"])
        self.assertEqual(payload["status"], "draft")

    def test_explain_json(self) -> None:
        result = self.run_cli(
            "explain", "data/rubrics/sample_rubric.json", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["draft_count"], 4)
        self.assertFalse(payload["approved_for_use"])
        self.assertIsNone(payload["final_grade"])

    def test_explain_markdown_output(self) -> None:
        output = self.tmp / "drafts.md"
        result = self.run_cli(
            "explain",
            "data/rubrics/sample_rubric.json",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Explanation Drafts", result.stdout)
        self.assertIn("Saved:", result.stdout)
        self.assertIn("DRAFT", output.read_text(encoding="utf-8"))

    def test_explain_json_with_output_stays_valid_json(self) -> None:
        output = self.tmp / "drafts.md"
        result = self.run_cli(
            "explain",
            "data/rubrics/sample_rubric.json",
            "--json",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["draft_count"], 4)
        self.assertTrue(output.is_file())
        self.assertNotIn("Saved:", result.stdout)

    def test_checklist_json_with_output_stays_valid_json(self) -> None:
        output = self.tmp / "checklist.md"
        result = self.run_cli(
            "checklist",
            "data/rubrics/sample_rubric.json",
            "--json",
            "--out",
            str(output),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["counts"]["total"], 22)
        self.assertTrue(output.is_file())
        self.assertNotIn("Saved:", result.stdout)

    def test_checklist_json(self) -> None:
        result = self.run_cli(
            "checklist", "data/rubrics/sample_rubric.json", "--json"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["counts"]["total"], 22)
        self.assertEqual(payload["counts"]["checked"], 0)

    def test_review_approved_flow(self) -> None:
        analysis_path = self.tmp / "analysis.json"
        review_path = self.tmp / "review.json"
        analyze = self.run_cli(
            "analyze",
            "data/rubrics/sample_rubric.json",
            "--out",
            str(analysis_path),
        )
        self.assertEqual(analyze.returncode, 0, analyze.stderr)
        result = self.run_cli(
            "review",
            str(analysis_path),
            "--reviewer",
            "Dr. Maya Chen",
            "--decision",
            "approved",
            "--note",
            "Checked against the department copy.",
            "--out",
            str(review_path),
            "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["review"]["status"], "approved")
        self.assertTrue(payload["explanations"]["approved_for_use"])
        self.assertIsNone(payload["grading"]["final_grade"])
        self.assertEqual(json.loads(review_path.read_text(encoding="utf-8")), payload)

    def test_review_blocked_for_critical_mismatch(self) -> None:
        analysis_path = self.tmp / "mismatch.json"
        analyze = self.run_cli(
            "analyze",
            "data/rubrics/mismatch_rubric.json",
            "--out",
            str(analysis_path),
        )
        self.assertEqual(analyze.returncode, 0, analyze.stderr)
        result = self.run_cli(
            "review",
            str(analysis_path),
            "--reviewer",
            "Reviewer One",
            "--decision",
            "approved",
            "--note",
            "Attempting approval.",
            "--no-save",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Approval blocked", result.stderr)

    def test_review_revalidates_with_active_config(self) -> None:
        payload = sample_payload()
        payload["criteria"][0]["weight_percent"] = 32
        rubric_path = self.write_json("tolerant_rubric.json", payload)
        config_path = self.write_json(
            "tolerant_config.json",
            {"validation": {"weight_tolerance_percent": 5.0}},
        )
        analysis_path = self.tmp / "tolerant_analysis.json"
        review_path = self.tmp / "tolerant_review.json"

        analyze = self.run_cli(
            "analyze",
            str(rubric_path),
            "--config",
            str(config_path),
            "--out",
            str(analysis_path),
            "--json",
        )
        self.assertEqual(analyze.returncode, 0, analyze.stderr)
        analyzed = json.loads(analyze.stdout)
        self.assertEqual(analyzed["mismatches"]["critical_count"], 0)

        default_review = self.run_cli(
            "review",
            str(analysis_path),
            "--reviewer",
            "Reviewer One",
            "--decision",
            "approved",
            "--no-save",
            "--json",
        )
        self.assertEqual(default_review.returncode, 2)
        self.assertIn("stale or has been edited", default_review.stderr)

        review = self.run_cli(
            "review",
            str(analysis_path),
            "--config",
            str(config_path),
            "--reviewer",
            "Reviewer One",
            "--decision",
            "approved",
            "--out",
            str(review_path),
            "--json",
        )
        self.assertEqual(review.returncode, 0, review.stderr)
        reviewed = json.loads(review.stdout)
        self.assertEqual(reviewed["review"]["status"], "approved")
        self.assertIsNone(reviewed["grading"]["final_grade"])

    def test_review_warning_requires_note(self) -> None:
        payload = sample_payload()
        payload["criteria"][0]["examples"] = []
        rubric_path = self.write_json("warning_rubric.json", payload)
        analysis_path = self.tmp / "warning_analysis.json"
        analyze = self.run_cli(
            "analyze", str(rubric_path), "--out", str(analysis_path)
        )
        self.assertEqual(analyze.returncode, 0, analyze.stderr)

        blocked = self.run_cli(
            "review",
            str(analysis_path),
            "--reviewer",
            "Reviewer One",
            "--decision",
            "approved",
            "--no-save",
        )
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("requires a reviewer note", blocked.stderr)

        allowed = self.run_cli(
            "review",
            str(analysis_path),
            "--reviewer",
            "Reviewer One",
            "--decision",
            "approved",
            "--note",
            "The missing example will be added by the department.",
            "--no-save",
        )
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertIn("Review recorded: approved", allowed.stdout)

    def test_missing_file_error(self) -> None:
        result = self.run_cli("extract", "missing.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Error [rubric_parse_error]", result.stderr)

    def test_json_error_output(self) -> None:
        result = self.run_cli("flags", "missing.json", "--json")
        self.assertEqual(result.returncode, 2)
        payload = json.loads(result.stderr)
        self.assertEqual(payload["error"], "rubric_parse_error")
        self.assertIn("message", payload)

    def test_unsupported_extension_error(self) -> None:
        path = self.write_text("rubric.csv", "a,b")
        result = self.run_cli("extract", str(path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unsupported", result.stderr)
