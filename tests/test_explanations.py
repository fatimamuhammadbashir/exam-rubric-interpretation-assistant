"""Tests for explanation drafts and rubric fidelity."""

from __future__ import annotations

import copy
import unittest

from src.criteria import normalize_rubric
from src.explanations import draft_explanations
from src.validator import validate_rubric

from tests.helpers import FIXED_NOW, TempProjectCase, sample_copy


class ExplanationTests(TempProjectCase):
    def drafts_for(self, payload: dict) -> dict:
        rubric = normalize_rubric(payload)
        mismatches = validate_rubric(rubric, self.config)
        return draft_explanations(rubric, mismatches, self.config)

    def test_drafts_one_explanation_per_criterion(self) -> None:
        rubric = self.load_sample()
        mismatches = validate_rubric(rubric, self.config)
        explanations = draft_explanations(rubric, mismatches, self.config)
        self.assertEqual(explanations["draft_count"], 4)
        self.assertEqual(len(explanations["drafts"]), 4)
        self.assertEqual(
            [draft["draft_id"] for draft in explanations["drafts"]],
            ["EXP-01", "EXP-02", "EXP-03", "EXP-04"],
        )

    def test_all_drafts_are_unapproved_and_ungraded(self) -> None:
        explanations = self.drafts_for(sample_copy())
        self.assertEqual(explanations["status"], "draft")
        self.assertTrue(explanations["human_review_required"])
        self.assertFalse(explanations["approved_for_use"])
        self.assertIsNone(explanations["final_grade"])
        self.assertFalse(explanations["grade_assigned"])
        self.assertIn("does not score", explanations["policy"])
        for draft in explanations["drafts"]:
            self.assertEqual(draft["status"], "draft")
            self.assertTrue(draft["human_review_required"])
            self.assertFalse(draft["approved_for_use"])
            self.assertIsNone(draft["final_grade"])
            self.assertFalse(draft["grade_assigned"])

    def test_uses_description_and_examples_verbatim(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        criterion = rubric["criteria"][0]
        self.assertEqual(draft["rubric_description"], criterion["description"])
        self.assertEqual(draft["examples"], criterion["examples"])
        self.assertIn(criterion["description"], draft["student_explanation_markdown"])
        for example in criterion["examples"]:
            self.assertIn(example, draft["student_explanation_markdown"])

    def test_full_credit_descriptor_is_exact_level(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        self.assertEqual(draft["full_credit_level"]["status"], "exact")
        self.assertEqual(draft["full_credit_level"]["points"], 30)
        self.assertEqual(draft["full_credit_level"]["label"], "Exemplary")

    def test_all_scoring_levels_are_quoted(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        criterion = rubric["criteria"][0]
        self.assertEqual(len(draft["scoring_levels"]), len(criterion["levels"]))
        for expected, actual in zip(criterion["levels"], draft["scoring_levels"]):
            self.assertEqual(actual["label"], expected["label"])
            self.assertEqual(actual["points"], expected["points"])
            self.assertEqual(actual["descriptor"], expected["descriptor"])
            self.assertIn(expected["descriptor"], draft["student_explanation_markdown"])

    def test_missing_example_is_not_invented(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["examples"] = []
        explanations = self.drafts_for(payload)
        draft = explanations["drafts"][0]
        self.assertEqual(draft["example_status"], "missing")
        self.assertEqual(draft["examples"], [])
        self.assertIn("No example was supplied", draft["student_explanation_markdown"])
        self.assertIn("missing_example", draft["review_flag_codes"])
        self.assertNotIn("for example", draft["student_explanation_markdown"].casefold())

    def test_missing_levels_is_handled_without_inventing_descriptor(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["levels"] = []
        draft = self.drafts_for(payload)["drafts"][0]
        self.assertEqual(draft["full_credit_level"]["status"], "missing")
        self.assertIn("No scoring-level descriptor", draft["student_explanation_markdown"])
        self.assertIn("missing_levels", draft["review_flag_codes"])

    def test_closest_level_is_labeled_for_review(self) -> None:
        payload = sample_copy()
        for level in payload["criteria"][0]["levels"]:
            level["points"] = min(level["points"], 24)
        draft = self.drafts_for(payload)["drafts"][0]
        self.assertEqual(draft["full_credit_level"]["status"], "closest")
        self.assertIn("No level matches", draft["student_explanation_markdown"])
        self.assertIn("reviewer must resolve", draft["student_explanation_markdown"])

    def test_weight_mismatch_is_exposed_in_draft(self) -> None:
        rubric = self.load_sample("mismatch_rubric.json")
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][2]
        self.assertIn("declared 40%", draft["weight_note"])
        self.assertIn("points share is 20%", draft["weight_note"])
        self.assertIn("reviewer must resolve", draft["weight_note"])

    def test_computed_weight_is_labeled_as_computed(self) -> None:
        payload = sample_copy()
        for criterion in payload["criteria"]:
            criterion.pop("weight_percent", None)
        explanation = self.drafts_for(payload)["drafts"][0]
        self.assertIn("not declared", explanation["weight_note"])
        self.assertEqual(explanation["computed_weight_percent"], 30.0)

    def test_duplicate_ids_keep_unique_draft_ids(self) -> None:
        rubric = self.load_sample("mismatch_rubric.json")
        drafts = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"]
        self.assertEqual(drafts[0]["criterion_id"], drafts[1]["criterion_id"])
        self.assertEqual(len({draft["draft_id"] for draft in drafts}), 3)

    def test_rule_note_and_integrity_snapshot(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        self.assertIn("does not add requirements", draft["rule_note"])
        self.assertIn("does not add requirements", draft["student_explanation_markdown"])
        self.assertEqual(draft["source_integrity"]["points"], 30)
        self.assertEqual(draft["source_integrity"]["declared_weight_percent"], 30)
        self.assertEqual(draft["source_integrity"]["level_count"], 4)
        self.assertEqual(draft["source_integrity"]["example_count"], 2)

    def test_common_errors_are_only_quoted_when_supplied(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        self.assertEqual(draft["common_errors"], rubric["criteria"][0]["common_errors"])
        for error in draft["common_errors"]:
            self.assertIn(error, draft["student_explanation_markdown"])

    def test_teaching_summary_quotes_rubric_description(self) -> None:
        rubric = self.load_sample()
        draft = draft_explanations(
            rubric, validate_rubric(rubric, self.config), self.config
        )["drafts"][0]
        self.assertIn(draft["rubric_description"], draft["teaching_summary"])

    def test_points_are_not_modified(self) -> None:
        payload = sample_copy()
        before = copy.deepcopy(payload)
        draft = self.drafts_for(payload)["drafts"][3]
        self.assertEqual(draft["points"], before["criteria"][3]["max_points"])
        self.assertEqual(payload, before)
