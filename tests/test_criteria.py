"""Tests for rubric extraction and numeric helpers."""

from __future__ import annotations

import math
import unittest

from src.criteria import (
    criteria_points_total,
    declared_weight_total,
    computed_weight_total,
    format_number,
    normalize_rubric,
    parse_number,
    rubric_fingerprint,
)
from src.errors import RubricParseError

from tests.helpers import make_criterion, make_rubric, sample_copy


class NumberTests(unittest.TestCase):
    def test_parse_number_accepts_numbers_and_suffixed_strings(self) -> None:
        cases = {
            30: 30,
            30.0: 30,
            2.5: 2.5,
            "30": 30,
            " 30 ": 30,
            "30 points": 30,
            "30%": 30,
            "2.5": 2.5,
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_number(raw), expected)

    def test_parse_number_rejects_invalid_values(self) -> None:
        for raw in (None, True, False, "abc", "1e3", "", math.inf, -math.inf, [], {}):
            with self.subTest(raw=raw):
                self.assertIsNone(parse_number(raw))

    def test_format_number_removes_trailing_zero(self) -> None:
        self.assertEqual(format_number(30.0), "30")
        self.assertEqual(format_number(2.5), "2.5")
        self.assertEqual(format_number(None), "not supplied")

    def test_totals_ignore_invalid_values(self) -> None:
        criteria = [
            {"max_points": 30, "declared_weight_percent": 30, "computed_weight_percent": 30},
            {"max_points": None, "declared_weight_percent": None, "computed_weight_percent": None},
            {"max_points": 20, "declared_weight_percent": 20, "computed_weight_percent": 20},
        ]
        self.assertEqual(criteria_points_total(criteria), 50)
        self.assertEqual(declared_weight_total(criteria), 50)
        self.assertEqual(computed_weight_total(criteria), 50.0)


class NormalizeRubricTests(unittest.TestCase):
    def test_extracts_metadata_and_criteria(self) -> None:
        payload = sample_copy()
        rubric = normalize_rubric(payload, source_name="sample.json", source_format="json")
        self.assertEqual(rubric["exam"]["exam_id"], "BIO-101-MID")
        self.assertEqual(rubric["exam"]["total_points"], 100)
        self.assertEqual(rubric["criteria"][0]["criterion_id"], "C1")
        self.assertEqual(rubric["criteria"][0]["max_points"], 30)
        self.assertEqual(rubric["source"]["name"], "sample.json")
        self.assertEqual(rubric["source"]["format"], "json")

    def test_computes_weight_when_not_declared(self) -> None:
        payload = make_rubric(criteria=[make_criterion(weight=None)])
        rubric = normalize_rubric(payload)
        criterion = rubric["criteria"][0]
        self.assertEqual(criterion["weight_source"], "computed")
        self.assertEqual(criterion["computed_weight_percent"], 50.0)
        self.assertEqual(criterion["weight_percent"], 50.0)
        self.assertIsNone(criterion["declared_weight_percent"])

    def test_preserves_declared_weight(self) -> None:
        payload = make_rubric(criteria=[make_criterion(weight=45)])
        rubric = normalize_rubric(payload)
        criterion = rubric["criteria"][0]
        self.assertEqual(criterion["declared_weight_percent"], 45)
        self.assertEqual(criterion["computed_weight_percent"], 50.0)
        self.assertEqual(criterion["weight_source"], "declared")

    def test_generates_ids_without_overwriting_declared_duplicates(self) -> None:
        payload = make_rubric(
            criteria=[
                make_criterion(criterion_id="", title="No Id"),
                make_criterion(criterion_id="C1", title="Duplicate A"),
                make_criterion(criterion_id="C1", title="Duplicate B"),
            ]
        )
        rubric = normalize_rubric(payload)
        self.assertEqual(rubric["criteria"][0]["criterion_id"], "C1")
        self.assertEqual(rubric["criteria"][0]["criterion_id_source"], "generated")
        self.assertEqual(rubric["criteria"][1]["criterion_id"], "C1")
        self.assertEqual(rubric["criteria"][2]["criterion_id"], "C1")
        self.assertEqual(
            [criterion["index"] for criterion in rubric["criteria"]], [1, 2, 3]
        )

    def test_normalizes_string_examples_and_aliases(self) -> None:
        payload = make_rubric(
            criteria=[
                {
                    "criterion_id": "C1",
                    "title": "Alias criterion",
                    "description": "Description",
                    "points": 100,
                    "weight": 100,
                    "scoring_levels": [
                        {
                            "name": "Full",
                            "score": 100,
                            "description": "Complete response.",
                        }
                    ],
                    "example": "Only one example",
                }
            ]
        )
        rubric = normalize_rubric(payload)
        criterion = rubric["criteria"][0]
        self.assertEqual(criterion["examples"], ["Only one example"])
        self.assertEqual(criterion["levels"][0]["label"], "Full")
        self.assertEqual(criterion["levels"][0]["points"], 100)
        self.assertEqual(criterion["levels"][0]["descriptor"], "Complete response.")

    def test_preserves_declared_schema_version(self) -> None:
        payload = make_rubric()
        payload["schema_version"] = "2.0"
        rubric = normalize_rubric(payload)
        self.assertEqual(rubric["schema_version"], "2.0")

    def test_invalid_declared_weight_is_preserved_as_invalid(self) -> None:
        payload = make_rubric(
            criteria=[make_criterion(weight=None, **{"weight_percent": "heavy"})]
        )
        rubric = normalize_rubric(payload)
        criterion = rubric["criteria"][0]
        self.assertTrue(criterion["declared_weight_present"])
        self.assertIsNone(criterion["declared_weight_percent"])
        self.assertEqual(criterion["weight_source"], "computed")

    def test_rejects_invalid_structures(self) -> None:
        cases = [
            [],
            {"criteria": []},
            {"exam": [], "criteria": []},
            {"exam": {}, "criteria": {}},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(RubricParseError):
                    normalize_rubric(payload)

    def test_rejects_invalid_text_and_list_values(self) -> None:
        cases = [
            make_rubric(criteria=[make_criterion(**{"title": 3})]),
            make_rubric(criteria=[make_criterion(**{"examples": [3]})]),
            make_rubric(criteria=[make_criterion(**{"levels": ["not an object"]})]),
            make_rubric(criteria=[make_criterion(**{"levels": [{"label": 4, "points": 10}]})]),
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(RubricParseError):
                    normalize_rubric(payload)

    def test_fingerprint_is_stable_and_content_sensitive(self) -> None:
        payload = sample_copy()
        first = rubric_fingerprint(normalize_rubric(payload))
        second = rubric_fingerprint(normalize_rubric(sample_copy()))
        changed = sample_copy()
        changed["criteria"][0]["max_points"] = 31
        third = rubric_fingerprint(normalize_rubric(changed))
        self.assertEqual(first, second)
        self.assertNotEqual(first, third)
        self.assertEqual(len(first), 64)
