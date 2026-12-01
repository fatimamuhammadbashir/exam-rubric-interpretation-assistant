"""Tests for JSON and Markdown rubric loading."""

from __future__ import annotations

import json
import unittest

from src.errors import RubricParseError
from src.loader import load_rubric, parse_markdown_rubric

from tests.helpers import RUBRICS, TempProjectCase


class JsonLoaderTests(TempProjectCase):
    def test_loads_json_sample(self) -> None:
        rubric = self.load_sample("sample_rubric.json")
        self.assertEqual(rubric["exam"]["title"], "Biology 101: Cells and Genetics Midterm")
        self.assertEqual(len(rubric["criteria"]), 4)
        self.assertEqual(rubric["criteria"][0]["examples"][0][:13], "A full-credit")
        self.assertEqual(rubric["source"]["name"], "sample_rubric.json")

    def test_source_stores_name_not_absolute_path(self) -> None:
        rubric = self.load_sample()
        self.assertNotIn("\\", rubric["source"]["name"])
        self.assertNotIn("/", rubric["source"]["name"])

    def test_utf8_bom_is_accepted(self) -> None:
        payload = {
            "exam": {"exam_id": "BOM-1", "title": "Bom", "total_points": 10},
            "criteria": [
                {
                    "criterion_id": "C1",
                    "title": "One",
                    "description": "A criterion.",
                    "max_points": 10,
                    "weight_percent": 100,
                    "levels": [{"label": "Full", "points": 10, "descriptor": "Done."}],
                    "examples": ["An example."],
                }
            ],
        }
        path = self.tmp / "bom.json"
        path.write_text("\ufeff" + json.dumps(payload), encoding="utf-8")
        rubric = load_rubric(path, self.config)
        self.assertEqual(rubric["exam"]["exam_id"], "BOM-1")

    def test_invalid_json_has_line_and_column(self) -> None:
        path = self.write_text("broken.json", '{"exam": {')
        with self.assertRaises(RubricParseError) as context:
            load_rubric(path, self.config)
        self.assertIn("line", str(context.exception))
        self.assertIn("column", str(context.exception))

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(RubricParseError):
            load_rubric(self.tmp / "missing.json", self.config)

    def test_unsupported_extension_raises(self) -> None:
        path = self.write_text("rubric.csv", "a,b,c")
        with self.assertRaises(RubricParseError) as context:
            load_rubric(path, self.config)
        self.assertIn("Unsupported", str(context.exception))

    def test_file_size_limit(self) -> None:
        config = json.loads(json.dumps(self.config))
        config["input"]["max_file_bytes"] = 1
        path = self.write_text("large.json", "{}")
        with self.assertRaises(RubricParseError) as context:
            load_rubric(path, config)
        self.assertIn("larger", str(context.exception))

    def test_json_root_must_be_object(self) -> None:
        path = self.write_json("root.json", [])
        with self.assertRaises(RubricParseError):
            load_rubric(path, self.config)


class MarkdownLoaderTests(TempProjectCase):
    def test_loads_markdown_sample(self) -> None:
        rubric = self.load_sample("sample_rubric.md")
        self.assertEqual(rubric["exam"]["exam_id"], "ENG-210-ESSAY")
        self.assertEqual(rubric["exam"]["total_points"], 100)
        self.assertEqual(len(rubric["criteria"]), 4)
        self.assertEqual(rubric["source"]["format"], "md")
        self.assertEqual(rubric["criteria"][1]["criterion_id"], "E2")
        self.assertEqual(len(rubric["criteria"][1]["examples"]), 4)

    def test_markdown_metadata_and_levels(self) -> None:
        criterion = self.load_sample("sample_rubric.md")["criteria"][0]
        self.assertEqual(criterion["max_points"], 25)
        self.assertEqual(criterion["declared_weight_percent"], 25)
        self.assertEqual(criterion["levels"][0]["label"], "Exemplary")
        self.assertEqual(criterion["levels"][0]["points"], 25)
        self.assertTrue(criterion["levels"][0]["descriptor"])

    def test_pipe_level_format_and_multiline_description(self) -> None:
        text = (
            "# Pipe Test\n"
            "Exam ID: PIPE-1\n"
            "Total Points: 10\n"
            "## Criterion: One\n"
            "Max Points: 10\n"
            "Weight: 100\n"
            "Description: First line of the description\n"
            "continues on the next line.\n"
            "Example: First example.\n"
            "Example: Second example.\n"
            "### Scoring Levels\n"
            "- Full | 10 | Complete response.\n"
            "- Partial | 5 | Partial response.\n"
        )
        payload = parse_markdown_rubric(text)
        criterion = payload["criteria"][0]
        self.assertEqual(criterion["title"], "One")
        self.assertEqual(
            criterion["description"],
            "First line of the description continues on the next line.",
        )
        self.assertEqual(criterion["examples"], ["First example.", "Second example."])
        self.assertEqual(criterion["levels"][0]["points"], 10)
        self.assertEqual(criterion["levels"][1]["descriptor"], "Partial response.")

    def test_examples_section_with_bullets(self) -> None:
        text = (
            "# Examples Test\n"
            "Total Points: 10\n"
            "## One\n"
            "Max Points: 10\n"
            "Description: Does the thing.\n"
            "Examples:\n"
            "- First bullet.\n"
            "- Second bullet.\n"
            "### Scoring Levels\n"
            "- Full (10): Done.\n"
        )
        payload = parse_markdown_rubric(text)
        self.assertEqual(payload["criteria"][0]["examples"], ["First bullet.", "Second bullet."])

    def test_generated_id_from_markdown(self) -> None:
        text = (
            "# No Id\n"
            "Total Points: 10\n"
            "## One\n"
            "Max Points: 10\n"
            "Description: Does the thing.\n"
            "### Scoring Levels\n"
            "- Full (10): Done.\n"
        )
        rubric = parse_markdown_rubric(text)
        self.assertEqual(rubric["criteria"][0]["criterion_id"], "")
        path = self.write_text("no_id.md", text)
        loaded = load_rubric(path, self.config)
        self.assertEqual(loaded["criteria"][0]["criterion_id"], "C1")
        self.assertEqual(loaded["criteria"][0]["criterion_id_source"], "generated")

    def test_empty_markdown_yields_empty_rubric_for_validation(self) -> None:
        rubric = parse_markdown_rubric("")
        self.assertEqual(rubric["exam"]["title"], "")
        self.assertEqual(rubric["criteria"], [])

    def test_unknown_metadata_is_ignored(self) -> None:
        text = (
            "# Unknown Test\n"
            "Total Points: 10\n"
            "Unrecognized: value\n"
            "## One\n"
            "Max Points: 10\n"
            "Description: Does the thing.\n"
            "### Scoring Levels\n"
            "- Full (10): Done.\n"
        )
        payload = parse_markdown_rubric(text)
        self.assertEqual(payload["criteria"][0]["title"], "One")

    def test_invalid_level_format_raises_with_line_number(self) -> None:
        text = (
            "# Bad Level\n"
            "Total Points: 10\n"
            "## One\n"
            "Max Points: 10\n"
            "Description: Does the thing.\n"
            "### Scoring Levels\n"
            "- This line has no point value\n"
        )
        with self.assertRaises(RubricParseError) as context:
            parse_markdown_rubric(text)
        self.assertIn("Line 7", str(context.exception))

    def test_txt_extension_uses_markdown_parser(self) -> None:
        text = (
            "# Text Test\n"
            "Exam ID: TXT-1\n"
            "Total Points: 10\n"
            "## One\n"
            "Max Points: 10\n"
            "Description: Does the thing.\n"
            "### Scoring Levels\n"
            "- Full (10): Done.\n"
        )
        path = self.write_text("rubric.txt", text)
        rubric = load_rubric(path, self.config)
        self.assertEqual(rubric["exam"]["exam_id"], "TXT-1")
        self.assertEqual(rubric["source"]["format"], "txt")

    def test_configured_extensions_are_enforced(self) -> None:
        config = json.loads(json.dumps(self.config))
        config["input"]["allowed_extensions"] = [".json"]
        with self.assertRaises(RubricParseError):
            load_rubric(RUBRICS / "sample_rubric.md", config)

    def test_non_utf8_file_raises(self) -> None:
        path = self.tmp / "binary.md"
        path.write_bytes(b"# Bad\n\xff\xfe")
        with self.assertRaises(RubricParseError):
            load_rubric(path, self.config)
