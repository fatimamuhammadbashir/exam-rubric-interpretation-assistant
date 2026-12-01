"""Tests for the deterministic demo transcript."""

from __future__ import annotations

import unittest

from demo import OUTPUT, build_transcript


class DemoTests(unittest.TestCase):
    def test_transcript_is_deterministic(self) -> None:
        self.assertEqual(build_transcript(), build_transcript())

    def test_transcript_covers_all_requirements(self) -> None:
        transcript = build_transcript()
        required = [
            "1. Upload and extract the rubric",
            "2. Validate the clean rubric",
            "3. Draft explanation with rubric-supplied examples",
            "4. Reviewer checklist",
            "5. Flag mismatches in a second rubric",
            "6. Human review gate",
            "7. Approval is blocked when critical mismatches remain",
            "8. Safety check",
        ]
        for heading in required:
            self.assertIn(heading, transcript)

    def test_transcript_reports_no_grades_and_blocked_approval(self) -> None:
        transcript = build_transcript()
        self.assertIn("Final grade: None (not assigned)", transcript)
        self.assertIn("No final grade was assigned", transcript)
        self.assertIn("Blocked: Approval blocked", transcript)
        self.assertNotIn("Final grade: 0", transcript)
        self.assertNotIn("Final grade: 85", transcript)

    def test_transcript_contains_sample_counts(self) -> None:
        transcript = build_transcript()
        self.assertIn("Criteria: 4", transcript)
        self.assertIn("Items: 22", transcript)
        self.assertIn("5 critical, 3 warning(s)", transcript)

    def test_demo_output_path_is_in_project(self) -> None:
        self.assertEqual(OUTPUT.name, "demo_transcript.md")
        self.assertEqual(OUTPUT.parent.name, "outputs")
