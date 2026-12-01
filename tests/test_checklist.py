"""Tests for the human reviewer checklist."""

from __future__ import annotations

import unittest

from src.checklist import build_checklist
from src.criteria import normalize_rubric
from src.explanations import draft_explanations
from src.validator import validate_rubric

from tests.helpers import TempProjectCase, sample_copy


class ChecklistTests(TempProjectCase):
    def build_for(self, payload: dict) -> dict:
        rubric = normalize_rubric(payload)
        mismatches = validate_rubric(rubric, self.config)
        explanations = draft_explanations(rubric, mismatches, self.config)
        return build_checklist(rubric, mismatches, explanations)

    def test_clean_checklist_has_global_and_per_criterion_items(self) -> None:
        checklist = self.build_for(sample_copy())
        self.assertEqual(checklist["counts"]["total"], 22)
        self.assertEqual(checklist["counts"]["action_required"], 0)
        self.assertEqual(checklist["counts"]["verify"], 22)
        self.assertEqual(checklist["counts"]["checked"], 0)
        self.assertFalse(checklist["approval_blocked"])
        self.assertEqual(checklist["status"], "pending_human_review")

    def test_all_items_start_unchecked(self) -> None:
        checklist = self.build_for(sample_copy())
        self.assertTrue(all(not item["checked"] for item in checklist["items"]))
        self.assertTrue(all(item["reviewer"] is None for item in checklist["items"]))
        self.assertTrue(all(item["note"] == "" for item in checklist["items"]))

    def test_item_ids_are_unique(self) -> None:
        checklist = self.build_for(sample_copy())
        ids = [item["item_id"] for item in checklist["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids[0], "CHK-01")
        self.assertEqual(ids[-1], f"CHK-{len(ids):02d}")

    def test_each_criterion_has_four_items(self) -> None:
        checklist = self.build_for(sample_copy())
        for index in range(1, 5):
            items = [
                item
                for item in checklist["items"]
                if item["criterion_index"] == index
            ]
            self.assertEqual(len(items), 4)

    def test_mismatch_rubric_has_action_items(self) -> None:
        checklist = self.build_for(sample_copy("mismatch_rubric.json"))
        self.assertGreater(checklist["counts"]["action_required"], 0)
        self.assertTrue(checklist["approval_blocked"])
        self.assertIn("total_points_mismatch", checklist["review_gate"] + " " + " ".join(
            code for item in checklist["items"] for code in item["flag_codes"]
        ))

    def test_missing_example_creates_action_item(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["examples"] = []
        checklist = self.build_for(payload)
        self.assertGreater(checklist["counts"]["action_required"], 0)
        self.assertFalse(checklist["approval_blocked"])
        actions = [
            item for item in checklist["items"] if item["status"] == "action_required"
        ]
        self.assertTrue(
            any("missing_example" in item["flag_codes"] for item in actions)
        )
        self.assertTrue(
            any("No rubric example was supplied" in item["evidence"] for item in actions)
        )

    def test_missing_levels_create_action_item(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["levels"] = []
        checklist = self.build_for(payload)
        actions = [
            item for item in checklist["items"] if item["status"] == "action_required"
        ]
        self.assertTrue(
            any("missing_levels" in item["flag_codes"] for item in actions)
        )

    def test_instructions_make_human_review_explicit(self) -> None:
        checklist = self.build_for(sample_copy())
        self.assertIn("qualified human reviewer", checklist["instructions"])
        self.assertIn("does not complete the review", checklist["instructions"])
        self.assertIn("No final grade", checklist["review_gate"])
        self.assertIn("block approval", checklist["review_gate"])

    def test_weights_evidence_distinguishes_declared_and_computed(self) -> None:
        payload = sample_copy()
        for criterion in payload["criteria"]:
            criterion.pop("weight_percent", None)
        checklist = self.build_for(payload)
        weight_item = next(
            item
            for item in checklist["items"]
            if "weights sum" in item["action"]
        )
        self.assertIn("No weights were declared", weight_item["evidence"])
        self.assertEqual(weight_item["status"], "verify")

    def test_duplicate_ids_still_have_unique_checklist_items(self) -> None:
        checklist = self.build_for(sample_copy("mismatch_rubric.json"))
        ids = [item["item_id"] for item in checklist["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        criterion_items = [
            item for item in checklist["items"] if item["scope"] == "criterion"
        ]
        self.assertEqual(len(criterion_items), 12)
