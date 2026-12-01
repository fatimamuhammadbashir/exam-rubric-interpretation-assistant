"""Tests for complete rubric analysis output."""

from __future__ import annotations

import json
import unittest

from src.analysis import LIMITATIONS, analyze_rubric
from src.criteria import normalize_rubric
from tests.helpers import FIXED_NOW, TempProjectCase, sample_copy


class AnalysisTests(TempProjectCase):
    def test_complete_analysis_structure(self) -> None:
        analysis = self.analyze_sample()
        for key in (
            "analysis_id",
            "status",
            "generated_at_utc",
            "assistant",
            "rubric_fingerprint",
            "rubric",
            "summary",
            "mismatches",
            "explanations",
            "checklist",
            "review",
            "grading",
            "history",
            "limitations",
        ):
            self.assertIn(key, analysis)
        self.assertEqual(analysis["schema_version"], "1.0")
        self.assertEqual(analysis["status"], "draft")

    def test_summary_counts_match_sample(self) -> None:
        summary = self.analyze_sample()["summary"]
        self.assertEqual(summary["criteria_count"], 4)
        self.assertEqual(summary["declared_total_points"], 100)
        self.assertEqual(summary["criteria_total_points"], 100)
        self.assertEqual(summary["points_difference"], 0)
        self.assertEqual(summary["declared_weight_total"], 100)
        self.assertEqual(summary["computed_weight_total"], 100.0)
        self.assertEqual(summary["example_count"], 8)
        self.assertEqual(summary["missing_example_count"], 0)
        self.assertEqual(summary["critical_flag_count"], 0)
        self.assertEqual(summary["warning_flag_count"], 0)
        self.assertTrue(summary["review_required"])

    def test_analysis_id_and_fingerprint_are_stable(self) -> None:
        first = self.analyze_sample()
        second = self.analyze_sample()
        self.assertEqual(first["analysis_id"], second["analysis_id"])
        self.assertEqual(first["rubric_fingerprint"], second["rubric_fingerprint"])
        self.assertTrue(first["analysis_id"].startswith("ANALYSIS-BIO-101-MID-"))
        self.assertEqual(len(first["rubric_fingerprint"]), 64)

    def test_analysis_is_deterministic_with_fixed_time(self) -> None:
        first = self.analyze_sample()
        second = self.analyze_sample()
        self.assertEqual(
            json.dumps(first, sort_keys=True, ensure_ascii=False),
            json.dumps(second, sort_keys=True, ensure_ascii=False),
        )
        self.assertEqual(first["generated_at_utc"], "2026-01-01T12:00:00Z")

    def test_analysis_always_pending_human_review(self) -> None:
        analysis = self.analyze_sample()
        self.assertEqual(analysis["review"]["status"], "pending_human_review")
        self.assertIsNone(analysis["review"]["reviewer"])
        self.assertIsNone(analysis["review"]["reviewed_at_utc"])
        self.assertFalse(analysis["explanations"]["approved_for_use"])
        self.assertEqual(analysis["checklist"]["counts"]["checked"], 0)

    def test_no_final_grade_is_ever_assigned(self) -> None:
        analysis = self.analyze_sample()
        self.assertIsNone(analysis["grading"]["final_grade"])
        self.assertFalse(analysis["grading"]["grades_assigned"])
        self.assertTrue(analysis["grading"]["human_review_required"])
        self.assertIsNone(analysis["summary"]["final_grade"])
        self.assertIsNone(analysis["review"]["final_grade"])
        for draft in analysis["explanations"]["drafts"]:
            self.assertIsNone(draft["final_grade"])
            self.assertFalse(draft["grade_assigned"])

    def test_mismatch_analysis_remains_draft(self) -> None:
        analysis = self.analyze_sample("mismatch_rubric.json")
        self.assertEqual(analysis["mismatches"]["critical_count"], 5)
        self.assertEqual(analysis["mismatches"]["warning_count"], 3)
        self.assertTrue(analysis["mismatches"]["approval_blocked"])
        self.assertEqual(analysis["review"]["status"], "pending_human_review")
        self.assertEqual(analysis["explanations"]["status"], "draft")
        self.assertTrue(analysis["checklist"]["approval_blocked"])

    def test_history_records_creation_without_grade(self) -> None:
        analysis = self.analyze_sample()
        self.assertEqual(len(analysis["history"]), 1)
        event = analysis["history"][0]
        self.assertEqual(event["action"], "analysis_created")
        self.assertEqual(event["review_status"], "pending_human_review")
        self.assertIsNone(event["final_grade"])

    def test_limitations_are_included(self) -> None:
        analysis = self.analyze_sample()
        self.assertEqual(analysis["limitations"], LIMITATIONS)
        combined = " ".join(analysis["limitations"]).casefold()
        self.assertIn("no final grade", combined)
        self.assertIn("never invents", combined)

    def test_criterion_explanations_and_checklist_are_linked(self) -> None:
        analysis = self.analyze_sample()
        self.assertEqual(
            len(analysis["explanations"]["drafts"]),
            analysis["summary"]["criteria_count"],
        )
        self.assertEqual(
            analysis["checklist"]["counts"]["total"],
            6 + 4 * analysis["summary"]["criteria_count"],
        )

    def test_analysis_source_and_rubric_are_preserved(self) -> None:
        analysis = self.analyze_sample()
        self.assertEqual(analysis["rubric"]["source"]["name"], "sample_rubric.json")
        self.assertEqual(analysis["rubric"]["exam"]["exam_id"], "BIO-101-MID")
        self.assertEqual(len(analysis["rubric"]["criteria"]), 4)

    def test_changed_rubric_changes_fingerprint_and_id(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["description"] += " Include one example."
        first = self.analyze_sample()
        second = analyze_rubric(normalize_rubric(payload), config=self.config, now=FIXED_NOW)
        self.assertNotEqual(first["rubric_fingerprint"], second["rubric_fingerprint"])
        self.assertNotEqual(first["analysis_id"], second["analysis_id"])
