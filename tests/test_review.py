"""Tests for the human-review gate."""

from __future__ import annotations

import copy
import unittest

from src.analysis import analyze_rubric
from src.criteria import normalize_rubric
from src.errors import ReviewError
from src.review import review_analysis

from tests.helpers import FIXED_NOW, TempProjectCase, sample_copy


class ReviewGateTests(TempProjectCase):
    def test_clean_analysis_can_be_approved(self) -> None:
        analysis = self.analyze_sample()
        reviewed = review_analysis(
            analysis,
            reviewer="Dr. Maya Chen",
            decision="approved",
            note="Checked all criteria against the department copy.",
            now=FIXED_NOW,
        )
        self.assertEqual(reviewed["status"], "approved_for_use")
        self.assertEqual(reviewed["review"]["status"], "approved")
        self.assertEqual(reviewed["review"]["reviewer"], "Dr. Maya Chen")
        self.assertEqual(reviewed["review"]["reviewed_at_utc"], "2026-01-01T12:00:00Z")
        self.assertTrue(reviewed["explanations"]["approved_for_use"])
        self.assertEqual(reviewed["explanations"]["status"], "approved_for_use")
        self.assertEqual(reviewed["checklist"]["status"], "approved")
        self.assertEqual(
            reviewed["checklist"]["counts"]["checked"],
            reviewed["checklist"]["counts"]["total"],
        )
        self.assertTrue(all(item["checked"] for item in reviewed["checklist"]["items"]))
        self.assertFalse(reviewed["review_required"])
        self.assertFalse(reviewed["summary"]["review_required"])

    def test_approval_never_assigns_a_grade(self) -> None:
        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Dr. Maya Chen",
            decision="approved",
            note="Approved for classroom explanation use.",
            now=FIXED_NOW,
        )
        self.assertIsNone(reviewed["grading"]["final_grade"])
        self.assertFalse(reviewed["grading"]["grades_assigned"])
        self.assertTrue(reviewed["grading"]["human_review_required"])
        self.assertIsNone(reviewed["review"]["final_grade"])
        self.assertIsNone(reviewed["summary"]["final_grade"])
        self.assertEqual(
            reviewed["review"]["approval_scope"],
            "Explanatory drafts only; no final grade is authorized.",
        )

    def test_approval_does_not_mutate_original(self) -> None:
        analysis = self.analyze_sample()
        before = copy.deepcopy(analysis)
        review_analysis(
            analysis,
            reviewer="Reviewer One",
            decision="approved",
            now=FIXED_NOW,
        )
        self.assertEqual(analysis, before)
        self.assertEqual(analysis["review"]["status"], "pending_human_review")

    def test_critical_mismatch_blocks_approval(self) -> None:
        analysis = self.analyze_sample("mismatch_rubric.json")
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Dr. Maya Chen",
                decision="approved",
                note="Attempting approval.",
                now=FIXED_NOW,
            )
        self.assertIn("Approval blocked", context.exception.message)
        self.assertEqual(
            context.exception.details["critical_count"], 5
        )
        self.assertIsNone(analysis["grading"]["final_grade"])

    def test_warning_only_approval_requires_a_note(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["examples"] = []
        analysis = analyze_rubric(
            normalize_rubric(payload), config=self.config, now=FIXED_NOW
        )
        self.assertEqual(analysis["mismatches"]["critical_count"], 0)
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="approved",
                now=FIXED_NOW,
            )
        self.assertEqual(context.exception.field, "note")
        reviewed = review_analysis(
            analysis,
            reviewer="Reviewer One",
            decision="approved",
            note="The department will add the missing example; wording otherwise approved.",
            now=FIXED_NOW,
        )
        self.assertEqual(reviewed["review"]["status"], "approved")
        self.assertEqual(
            reviewed["review"]["acknowledged_warning_codes"], ["missing_example"]
        )

    def test_changes_requested_requires_note_and_keeps_checklist_open(self) -> None:
        analysis = self.analyze_sample()
        with self.assertRaises(ReviewError):
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="changes_requested",
                now=FIXED_NOW,
            )
        reviewed = review_analysis(
            analysis,
            reviewer="Reviewer One",
            decision="changes_requested",
            note="Rewrite the first draft in simpler language.",
            now=FIXED_NOW,
        )
        self.assertEqual(reviewed["status"], "revision_required")
        self.assertEqual(reviewed["explanations"]["status"], "revision_required")
        self.assertFalse(reviewed["explanations"]["approved_for_use"])
        self.assertEqual(reviewed["checklist"]["counts"]["checked"], 0)
        self.assertIsNone(reviewed["grading"]["final_grade"])

    def test_rejection_is_recorded_without_grades(self) -> None:
        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Reviewer One",
            decision="rejected",
            note="The department rubric is out of date.",
            now=FIXED_NOW,
        )
        self.assertEqual(reviewed["status"], "rejected")
        self.assertEqual(reviewed["explanations"]["status"], "rejected")
        self.assertIsNone(reviewed["grading"]["final_grade"])
        self.assertFalse(reviewed["grading"]["grades_assigned"])

    def test_already_reviewed_analysis_cannot_be_reviewed_again(self) -> None:
        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Reviewer One",
            decision="approved",
            now=FIXED_NOW,
        )
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                reviewed,
                reviewer="Reviewer Two",
                decision="approved",
                now=FIXED_NOW,
            )
        self.assertIn("already been reviewed", context.exception.message)

    def test_hidden_critical_flags_cannot_be_approved(self) -> None:
        analysis = self.analyze_sample("mismatch_rubric.json")
        self.assertEqual(analysis["mismatches"]["critical_count"], 5)
        analysis["mismatches"]["critical_count"] = 0
        analysis["mismatches"]["warning_count"] = 0
        analysis["mismatches"]["flag_codes"] = []
        analysis["mismatches"]["flags"] = []
        analysis["mismatches"]["has_critical"] = False
        analysis["mismatches"]["approval_blocked"] = False
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="approved",
                note="Attempting to approve an edited analysis.",
                now=FIXED_NOW,
            )
        self.assertEqual(context.exception.field, "analysis")
        self.assertIn("stale or has been edited", context.exception.message)

    def test_stale_mismatch_summary_cannot_be_approved(self) -> None:
        analysis = self.analyze_sample()
        analysis["mismatches"]["warning_count"] = 1
        analysis["mismatches"]["flag_codes"] = ["missing_example"]
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="approved",
                note="The stored warning summary is stale.",
                now=FIXED_NOW,
            )
        self.assertIn("stale or has been edited", context.exception.message)

    def test_changed_rubric_without_updated_fingerprint_is_rejected(self) -> None:
        analysis = self.analyze_sample()
        original_fingerprint = analysis["rubric_fingerprint"]
        analysis["rubric"]["exam"]["title"] = "Altered after analysis"
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="approved",
                now=FIXED_NOW,
            )
        self.assertIn(
            "fingerprint does not match", context.exception.message
        )
        self.assertEqual(analysis["rubric_fingerprint"], original_fingerprint)

    def test_missing_rubric_fingerprint_is_rejected(self) -> None:
        analysis = self.analyze_sample()
        analysis["rubric_fingerprint"] = ""
        with self.assertRaises(ReviewError) as context:
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="approved",
                now=FIXED_NOW,
            )
        self.assertIn("missing a rubric fingerprint", context.exception.message)

    def test_integrity_failure_applies_to_every_decision_and_does_not_mutate(
        self,
    ) -> None:
        analysis = self.analyze_sample("mismatch_rubric.json")
        analysis["mismatches"]["critical_count"] = 0
        before = copy.deepcopy(analysis)
        with self.assertRaises(ReviewError):
            review_analysis(
                analysis,
                reviewer="Reviewer One",
                decision="changes_requested",
                note="Requesting changes on an edited analysis.",
                now=FIXED_NOW,
            )
        self.assertEqual(analysis, before)

    def test_reviewer_name_validation(self) -> None:
        analysis = self.analyze_sample()
        for name in ("", " ", "A", "A" * 81, "Line\nBreak", 5, None):
            with self.subTest(name=name):
                with self.assertRaises(ReviewError) as context:
                    review_analysis(
                        analysis,
                        reviewer=name,
                        decision="approved",
                        now=FIXED_NOW,
                    )
                self.assertEqual(context.exception.field, "reviewer")

    def test_note_validation(self) -> None:
        analysis = self.analyze_sample()
        for note in (5, "x" * 1001, "bad\x00note"):
            with self.subTest(note=note):
                with self.assertRaises(ReviewError) as context:
                    review_analysis(
                        analysis,
                        reviewer="Reviewer One",
                        decision="changes_requested",
                        note=note,
                        now=FIXED_NOW,
                    )
                self.assertEqual(context.exception.field, "note")

    def test_invalid_decision_is_rejected(self) -> None:
        for decision in ("maybe", [], None):
            with self.subTest(decision=decision):
                with self.assertRaises(ReviewError):
                    review_analysis(
                        self.analyze_sample(),
                        reviewer="Reviewer One",
                        decision=decision,
                        now=FIXED_NOW,
                    )

    def test_missing_sections_are_rejected(self) -> None:
        with self.assertRaises(ReviewError):
            review_analysis(
                {"review": {"status": "pending_human_review"}},
                reviewer="Reviewer One",
                decision="approved",
                now=FIXED_NOW,
            )

    def test_history_records_human_decision(self) -> None:
        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Reviewer One",
            decision="approved",
            note="Approved.",
            now=FIXED_NOW,
        )
        event = reviewed["history"][-1]
        self.assertEqual(event["action"], "human_review")
        self.assertEqual(event["actor"], "Reviewer One")
        self.assertEqual(event["decision"], "approved")
        self.assertIsNone(event["final_grade"])
