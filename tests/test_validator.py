"""Tests for rubric mismatch validation."""

from __future__ import annotations

import copy
import unittest

from src.criteria import normalize_rubric
from src.validator import validate_rubric

from tests.helpers import (
    TempProjectCase,
    make_criterion,
    make_rubric,
    sample_copy,
)


class ValidationTests(TempProjectCase):
    def validate_payload(self, payload: dict) -> dict:
        return validate_rubric(normalize_rubric(payload), self.config)

    def codes(self, payload: dict) -> list[str]:
        return [flag["code"] for flag in self.validate_payload(payload)["flags"]]

    def test_clean_json_sample_has_no_flags(self) -> None:
        rubric = self.load_sample("sample_rubric.json")
        mismatches = validate_rubric(rubric, self.config)
        self.assertEqual(mismatches["flags"], [])
        self.assertEqual(mismatches["critical_count"], 0)
        self.assertEqual(mismatches["warning_count"], 0)
        self.assertFalse(mismatches["has_critical"])
        self.assertFalse(mismatches["approval_blocked"])
        self.assertTrue(mismatches["requires_human_review"])
        self.assertEqual(mismatches["summary"], "0 critical and 0 warnings.")

    def test_clean_markdown_sample_has_no_flags(self) -> None:
        rubric = self.load_sample("sample_rubric.md")
        mismatches = validate_rubric(rubric, self.config)
        self.assertEqual(mismatches["flags"], [])
        self.assertEqual(mismatches["total_count"], 0)

    def test_empty_rubric_is_critical(self) -> None:
        payload = make_rubric(criteria=[])
        mismatches = self.validate_payload(payload)
        self.assertIn("empty_rubric", mismatches["flag_codes"])
        self.assertTrue(mismatches["has_critical"])

    def test_missing_total_points_is_critical(self) -> None:
        payload = sample_copy()
        payload["exam"].pop("total_points")
        self.assertIn("invalid_total_points", self.codes(payload))

    def test_total_points_mismatch_is_critical(self) -> None:
        payload = sample_copy()
        payload["exam"]["total_points"] = 110
        mismatches = self.validate_payload(payload)
        self.assertIn("total_points_mismatch", mismatches["flag_codes"])
        flag = next(
            flag for flag in mismatches["flags"] if flag["code"] == "total_points_mismatch"
        )
        self.assertEqual(flag["evidence"]["declared_total_points"], 110)
        self.assertEqual(flag["evidence"]["criteria_total_points"], 100)

    def test_weight_sum_mismatch_is_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["weight_percent"] = 40
        self.assertIn("weight_sum_mismatch", self.codes(payload))

    def test_weight_points_mismatch_is_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][2]["weight_percent"] = 40
        self.assertIn("weight_points_mismatch", self.codes(payload))

    def test_incomplete_weights_warns(self) -> None:
        payload = sample_copy()
        payload["criteria"][0].pop("weight_percent")
        mismatches = self.validate_payload(payload)
        self.assertIn("incomplete_weights", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_invalid_weight_is_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["weight_percent"] = "heavy"
        self.assertIn("invalid_weight_percent", self.codes(payload))

    def test_duplicate_criterion_id_is_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][1]["criterion_id"] = payload["criteria"][0]["criterion_id"]
        mismatches = self.validate_payload(payload)
        flag = next(
            flag for flag in mismatches["flags"] if flag["code"] == "duplicate_criterion_id"
        )
        self.assertEqual(flag["scope"], "criterion")
        self.assertEqual(flag["criterion_index"], 2)

    def test_duplicate_title_warns(self) -> None:
        payload = sample_copy()
        payload["criteria"][1]["title"] = payload["criteria"][0]["title"]
        self.assertIn("duplicate_criterion_title", self.codes(payload))

    def test_missing_criterion_id_warns(self) -> None:
        payload = sample_copy()
        payload["criteria"][0].pop("criterion_id")
        mismatches = self.validate_payload(payload)
        self.assertIn("missing_criterion_id", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_missing_title_description_and_points_are_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][0].pop("title")
        payload["criteria"][0].pop("description")
        payload["criteria"][0].pop("max_points")
        codes = self.codes(payload)
        self.assertIn("missing_criterion_title", codes)
        self.assertIn("missing_description", codes)
        self.assertIn("invalid_criterion_points", codes)

    def test_missing_levels_warns(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["levels"] = []
        mismatches = self.validate_payload(payload)
        self.assertIn("missing_levels", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_invalid_and_out_of_range_level_points_are_critical(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["levels"][0]["points"] = "top"
        payload["criteria"][0]["levels"][1]["points"] = 45
        codes = self.codes(payload)
        self.assertIn("invalid_level_points", codes)
        self.assertIn("level_points_out_of_range", codes)

    def test_duplicate_and_missing_level_warnings(self) -> None:
        payload = sample_copy()
        duplicated = copy.deepcopy(payload["criteria"][0]["levels"][1])
        duplicated["label"] = "Exemplary"
        payload["criteria"][0]["levels"].append(duplicated)
        payload["criteria"][0]["levels"][1]["descriptor"] = ""
        codes = self.codes(payload)
        self.assertIn("duplicate_level_label", codes)
        self.assertIn("duplicate_level_points", codes)
        self.assertIn("missing_level_descriptor", codes)

    def test_no_full_credit_level_warns(self) -> None:
        payload = sample_copy()
        for level in payload["criteria"][0]["levels"]:
            level["points"] = min(level["points"], 24)
        mismatches = self.validate_payload(payload)
        self.assertIn("no_full_credit_level", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_missing_example_warns(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["examples"] = []
        mismatches = self.validate_payload(payload)
        self.assertIn("missing_example", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_unsupported_schema_version_warns(self) -> None:
        payload = sample_copy()
        payload["schema_version"] = "2.0"
        mismatches = self.validate_payload(payload)
        self.assertIn("unsupported_schema_version", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_passing_points_out_of_range_warns(self) -> None:
        payload = sample_copy()
        payload["exam"]["passing_points"] = 105
        mismatches = self.validate_payload(payload)
        self.assertIn("passing_points_out_of_range", mismatches["flag_codes"])
        self.assertFalse(mismatches["has_critical"])

    def test_missing_exam_metadata_warns(self) -> None:
        payload = sample_copy()
        payload["exam"]["exam_id"] = ""
        payload["exam"]["title"] = ""
        mismatches = self.validate_payload(payload)
        codes = mismatches["flag_codes"]
        self.assertIn("missing_exam_id", codes)
        self.assertIn("missing_exam_title", codes)

    def test_flags_are_sorted_with_critical_first(self) -> None:
        payload = sample_copy()
        payload["exam"]["passing_points"] = 105
        payload["criteria"][0]["examples"] = []
        payload["exam"]["total_points"] = 110
        flags = self.validate_payload(payload)["flags"]
        severities = [flag["severity"] for flag in flags]
        self.assertEqual(severities, sorted(severities, key=lambda value: 0 if value == "critical" else 1))
        self.assertEqual(flags[0]["severity"], "critical")

    def test_every_flag_requires_human_review(self) -> None:
        payload = sample_copy()
        payload["criteria"][0]["examples"] = []
        for flag in self.validate_payload(payload)["flags"]:
            self.assertTrue(flag["requires_human_review"])
            self.assertIn(flag["scope"], {"exam", "criterion"})

    def test_validation_does_not_repair_the_rubric(self) -> None:
        payload = sample_copy()
        before = copy.deepcopy(payload)
        self.validate_payload(payload)
        self.assertEqual(payload, before)

    def test_mismatch_sample_flags(self) -> None:
        rubric = self.load_sample("mismatch_rubric.json")
        mismatches = validate_rubric(rubric, self.config)
        self.assertTrue(mismatches["has_critical"])
        expected = {
            "total_points_mismatch",
            "weight_sum_mismatch",
            "duplicate_criterion_id",
            "level_points_out_of_range",
            "weight_points_mismatch",
            "missing_example",
            "no_full_credit_level",
            "passing_points_out_of_range",
        }
        self.assertTrue(expected.issubset(set(mismatches["flag_codes"])))
        criterion_flags = [
            flag for flag in mismatches["flags"] if flag["scope"] == "criterion"
        ]
        self.assertTrue(criterion_flags)
        self.assertTrue(all(flag["criterion_id"] for flag in criterion_flags))
