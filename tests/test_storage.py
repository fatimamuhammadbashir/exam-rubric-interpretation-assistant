"""Tests for local storage helpers."""

from __future__ import annotations

import json
import unittest

from src.errors import StorageError
from src.storage import (
    atomic_write_text,
    default_analysis_path,
    default_review_path,
    load_analysis,
    read_json,
    sanitize_filename,
    write_json,
    write_markdown,
)

from tests.helpers import TempProjectCase


class StorageTests(TempProjectCase):
    def test_atomic_write_text_creates_parents_and_reads_back(self) -> None:
        path = self.tmp / "nested" / "folder" / "note.txt"
        result = atomic_write_text(path, "hello\nworld\n")
        self.assertEqual(result, path)
        self.assertEqual(path.read_text(encoding="utf-8"), "hello\nworld\n")

    def test_atomic_write_leaves_no_temporary_files(self) -> None:
        path = self.tmp / "note.txt"
        atomic_write_text(path, "content")
        leftovers = [
            item.name
            for item in self.tmp.iterdir()
            if item.name.startswith(".note.txt.") or item.suffix == ".tmp"
        ]
        self.assertEqual(leftovers, [])

    def test_json_round_trip_preserves_unicode(self) -> None:
        path = self.tmp / "data.json"
        payload = {"name": "Maya", "note": "café — rubric", "count": 2}
        write_json(path, payload)
        self.assertEqual(read_json(path), payload)
        self.assertTrue(path.read_text(encoding="utf-8").endswith("\n"))

    def test_markdown_write_adds_final_newline(self) -> None:
        path = self.tmp / "report.md"
        write_markdown(path, "# Report")
        self.assertEqual(path.read_text(encoding="utf-8"), "# Report\n")

    def test_read_missing_file_raises(self) -> None:
        with self.assertRaises(StorageError):
            read_json(self.tmp / "missing.json")

    def test_read_invalid_json_raises(self) -> None:
        path = self.write_text("bad.json", "{")
        with self.assertRaises(StorageError):
            read_json(path)

    def test_load_analysis_validates_required_keys(self) -> None:
        path = self.write_json("analysis.json", {"analysis_id": "A"})
        with self.assertRaises(StorageError) as context:
            load_analysis(path)
        self.assertIn("missing", str(context.exception))

    def test_load_analysis_accepts_complete_analysis(self) -> None:
        analysis = self.analyze_sample()
        path = self.write_json("analysis.json", analysis)
        loaded = load_analysis(path)
        self.assertEqual(loaded["analysis_id"], analysis["analysis_id"])

    def test_default_paths_use_configured_directories(self) -> None:
        analysis = self.analyze_sample()
        analysis_path = default_analysis_path(analysis, self.config)
        review_path = default_review_path(analysis, self.config)
        self.assertEqual(analysis_path.parent, self.tmp / "var" / "analyses")
        self.assertTrue(analysis_path.name.endswith(".json"))
        self.assertEqual(review_path.parent, self.tmp / "var" / "reviews")
        self.assertTrue(review_path.name.endswith("-review.json"))

    def test_default_paths_use_root_for_relative_config(self) -> None:
        config = json.loads(json.dumps(self.config))
        config["storage"]["analysis_dir"] = "runtime/analyses"
        path = default_analysis_path(
            {"analysis_id": "ANALYSIS-TEST"}, config, root=self.tmp
        )
        self.assertEqual(path, self.tmp / "runtime" / "analyses" / "ANALYSIS-TEST.json")

    def test_sanitize_filename_prevents_traversal(self) -> None:
        self.assertEqual(sanitize_filename("../../evil name"), "evil-name")
        self.assertEqual(sanitize_filename(""), "record")
        self.assertNotIn("/", sanitize_filename("A/B"))
        self.assertNotIn("\\", sanitize_filename("A\\B"))
