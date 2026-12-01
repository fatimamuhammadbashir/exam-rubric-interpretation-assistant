"""Tests for Markdown rendering."""

from __future__ import annotations

import unittest

from src.render import (
    render_analysis_markdown,
    render_checklist_markdown,
    render_explanations_markdown,
    render_extract_markdown,
    render_flags_markdown,
    render_review_markdown,
)

from tests.helpers import FIXED_NOW, TempProjectCase


class RenderTests(TempProjectCase):
    def test_extract_render_contains_criteria_and_description(self) -> None:
        rubric = self.load_sample()
        markdown = render_extract_markdown(rubric)
        self.assertIn("# Rubric Criteria:", markdown)
        self.assertIn("Cell Structure and Function", markdown)
        self.assertIn("| 1 | C1 |", markdown)
        self.assertIn("**Description:** Explains the structure", markdown)
        self.assertTrue(markdown.endswith("\n"))

    def test_clean_flags_render_says_no_mismatches(self) -> None:
        analysis = self.analyze_sample()
        markdown = render_flags_markdown(analysis["mismatches"])
        self.assertIn("No rubric mismatches were detected", markdown)
        self.assertIn("Human review is still required", markdown)

    def test_mismatch_flags_render_codes_and_blocking_note(self) -> None:
        analysis = self.analyze_sample("mismatch_rubric.json")
        markdown = render_flags_markdown(analysis["mismatches"])
        self.assertIn("total_points_mismatch", markdown)
        self.assertIn("duplicate_criterion_id", markdown)
        self.assertIn("Critical flags block draft approval", markdown)

    def test_explanations_render_drafts_and_examples(self) -> None:
        analysis = self.analyze_sample()
        markdown = render_explanations_markdown(analysis["explanations"])
        self.assertIn("Explanation Drafts — Human Review Required", markdown)
        self.assertIn("DRAFT — HUMAN REVIEW REQUIRED", markdown)
        self.assertIn("A full-credit response might explain", markdown)
        self.assertIn("Final grade:** not assigned", markdown)

    def test_checklist_render_uses_unchecked_boxes(self) -> None:
        analysis = self.analyze_sample()
        markdown = render_checklist_markdown(analysis["checklist"])
        self.assertIn("## Reviewer Checklist", markdown)
        self.assertIn("- [ ] **CHK-01**", markdown)
        self.assertIn("[verify]", markdown)
        self.assertIn("does not complete the review", markdown)

    def test_checklist_render_uses_checked_boxes_after_approval(self) -> None:
        from src.review import review_analysis

        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Reviewer One",
            decision="approved",
            now=FIXED_NOW,
        )
        markdown = render_checklist_markdown(reviewed["checklist"])
        self.assertIn("- [x] **CHK-01**", markdown)
        self.assertNotIn("- [ ]", markdown)

    def test_review_pending_render(self) -> None:
        analysis = self.analyze_sample()
        markdown = render_review_markdown(analysis)
        self.assertIn("pending human review", markdown)
        self.assertIn("No final grade has been assigned", markdown)
        self.assertIn(analysis["grading"]["policy"], markdown)

    def test_review_approved_render(self) -> None:
        from src.review import review_analysis

        reviewed = review_analysis(
            self.analyze_sample(),
            reviewer="Reviewer One",
            decision="approved",
            note="Looks accurate.",
            now=FIXED_NOW,
        )
        markdown = render_review_markdown(reviewed)
        self.assertIn("**Decision:** approved", markdown)
        self.assertIn("**Reviewer:** Reviewer One", markdown)
        self.assertIn("Final grade:** not assigned", markdown)
        self.assertIn("Looks accurate.", markdown)

    def test_full_report_contains_required_sections_and_no_grade(self) -> None:
        analysis = self.analyze_sample()
        markdown = render_analysis_markdown(analysis)
        for heading in (
            "# Rubric Analysis:",
            "## Summary",
            "## Rubric Criteria:",
            "## Rubric Mismatches",
            "## Explanation Drafts",
            "## Reviewer Checklist",
            "## Human Review",
            "## Limitations",
        ):
            self.assertIn(heading, markdown)
        self.assertIn("No final grade is assigned", markdown)
        self.assertNotIn("Final grade: 0", markdown)

    def test_table_pipes_are_escaped(self) -> None:
        rubric = self.load_sample()
        rubric["criteria"][0]["title"] = "Cell | Structure"
        markdown = render_extract_markdown(rubric)
        self.assertIn("Cell \\| Structure", markdown)

    def test_render_is_reproducible(self) -> None:
        first = render_analysis_markdown(self.analyze_sample())
        second = render_analysis_markdown(self.analyze_sample())
        self.assertEqual(first, second)
