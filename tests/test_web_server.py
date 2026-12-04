"""Tests for the Rubric Lens JSON API and static hosting."""

from __future__ import annotations

import copy
import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.service import build_service
from src.web_server import create_web_server
from tests.helpers import RUBRICS, TempProjectCase, sample_payload


def request(url: str, headers: dict | None = None, data: bytes | None = None):
    try:
        with urlopen(
            Request(url, headers=headers or {}, data=data), timeout=10
        ) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def request_json(url: str, headers: dict | None = None, data: bytes | None = None):
    status, response_headers, body = request(url, headers=headers, data=data)
    return status, response_headers, json.loads(body.decode("utf-8"))


def post_json(url: str, payload: dict | str, headers: dict | None = None):
    body = (
        payload.encode("utf-8")
        if isinstance(payload, str)
        else json.dumps(payload).encode("utf-8")
    )
    merged = {"Content-Type": "application/json"}
    merged.update(headers or {})
    return request_json(url, headers=merged, data=body)


class WebServerTests(TempProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.static_dir = self.tmp / "dist"
        self.static_dir.mkdir()
        (self.static_dir / "index.html").write_text(
            '<!doctype html><html><body><div id="root">Rubric Lens</div></body></html>',
            encoding="utf-8",
        )
        assets = self.static_dir / "assets"
        assets.mkdir()
        (assets / "app.js").write_text(
            "console.log('rubric lens')", encoding="utf-8"
        )
        self.service = build_service(config=self.config, rubrics_dir=RUBRICS)
        self.server = create_web_server(
            self.service,
            host="127.0.0.1",
            port=0,
            static_dir=self.static_dir,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.addCleanup(self._stop_server)

    def _stop_server(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def get(self, path: str, params: dict | None = None, headers: dict | None = None):
        url = self.base_url + path
        if params:
            url += "?" + urlencode(params)
        return request_json(url, headers=headers)

    def sample_content(self, name: str = "sample_rubric.json") -> str:
        return (RUBRICS / name).read_text(encoding="utf-8-sig")

    def analyze(self, name: str = "sample_rubric.json", **extra):
        payload = {
            "content": self.sample_content(name),
            "filename": name,
            **extra,
        }
        return post_json(self.base_url + "/api/analyze", payload)

    def analyze_warning_only(self):
        payload = copy.deepcopy(sample_payload("sample_rubric.json"))
        payload["exam"].pop("exam_id", None)
        payload["exam"].pop("title", None)
        for criterion in payload["criteria"]:
            criterion.pop("examples", None)
        return post_json(
            self.base_url + "/api/analyze",
            {
                "content": json.dumps(payload),
                "filename": "warning-only.json",
            },
        )

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def test_health_reports_status_version_and_security_headers(self) -> None:
        status, headers, payload = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "exam-rubric-interpretation-assistant")
        self.assertEqual(payload["version"], "1.0.0")
        self.assertIn("saved_analyses", payload)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_meta_includes_limits_review_policy_and_public_samples(self) -> None:
        status, _, payload = self.get("/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(payload["app"], "Rubric Lens")
        self.assertEqual(payload["input"]["allowed_extensions"][0], ".json")
        self.assertEqual(payload["input"]["max_file_bytes"], 200000)
        self.assertEqual(payload["review"]["final_grade"], None)
        self.assertIn("no final grade", payload["review"]["approval_scope"])
        self.assertGreaterEqual(len(payload["samples"]), 3)
        sample = payload["samples"][0]
        self.assertNotIn("content", sample)
        self.assertNotIn("rubric", sample)
        self.assertIn("criteria_count", sample)

    def test_rubrics_list_and_detail_expose_real_sample_content(self) -> None:
        status, _, payload = self.get("/api/rubrics")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["count"], 3)
        ids = [item["id"] for item in payload["rubrics"]]
        self.assertIn("sample_rubric.json", ids)
        self.assertIn("mismatch_rubric.json", ids)

        status, _, detail = self.get("/api/rubrics/sample_rubric.json")
        self.assertEqual(status, 200)
        self.assertEqual(detail["exam_id"], "BIO-101-MID")
        self.assertIn('"schema_version"', detail["content"])
        self.assertEqual(len(detail["rubric"]["criteria"]), 4)

    def test_unknown_rubric_returns_404(self) -> None:
        status, _, payload = self.get("/api/rubrics/not-a-sample.json")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

    # ------------------------------------------------------------------
    # Analysis
    # ------------------------------------------------------------------

    def test_analyze_json_sample_saves_analysis_and_returns_markdown(self) -> None:
        status, _, payload = self.analyze()
        self.assertEqual(status, 201)
        analysis = payload["analysis"]
        self.assertEqual(analysis["rubric"]["exam"]["exam_id"], "BIO-101-MID")
        self.assertEqual(analysis["summary"]["criteria_count"], 4)
        self.assertEqual(analysis["review"]["status"], "pending_human_review")
        self.assertIsNone(analysis["grading"]["final_grade"])
        self.assertFalse(analysis["grading"]["grades_assigned"])
        self.assertIn("# Rubric Analysis:", payload["markdown"])
        self.assertEqual(
            payload["saved"]["json"], f"analyses/{analysis['analysis_id']}.json"
        )
        self.assertTrue(
            (self.tmp / "var" / "analyses" / f"{analysis['analysis_id']}.json").is_file()
        )

    def test_analyze_markdown_sample_uses_markdown_parser(self) -> None:
        status, _, payload = self.analyze("sample_rubric.md")
        self.assertEqual(status, 201)
        analysis = payload["analysis"]
        self.assertEqual(analysis["rubric"]["source"]["format"], "md")
        self.assertEqual(analysis["summary"]["criteria_count"], 4)
        self.assertEqual(analysis["summary"]["critical_flag_count"], 0)

    def test_analyze_by_rubric_id_loads_the_sample(self) -> None:
        status, _, payload = post_json(
            self.base_url + "/api/analyze",
            {"rubric_id": "sample_rubric.json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(
            payload["analysis"]["rubric"]["source"]["name"], "sample_rubric.json"
        )

    def test_analyze_mismatch_sample_reports_blocking_flags(self) -> None:
        status, _, payload = self.analyze("mismatch_rubric.json")
        self.assertEqual(status, 201)
        analysis = payload["analysis"]
        self.assertTrue(analysis["mismatches"]["has_critical"])
        self.assertTrue(analysis["mismatches"]["approval_blocked"])
        self.assertGreaterEqual(analysis["mismatches"]["critical_count"], 1)
        self.assertIsNone(analysis["grading"]["final_grade"])

    def test_analyze_rejects_missing_content_and_bad_filename(self) -> None:
        status, _, payload = post_json(self.base_url + "/api/analyze", {})
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "invalid_request")

        status, _, payload = post_json(
            self.base_url + "/api/analyze",
            {"content": "{}", "filename": "rubric.pdf"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "rubric_parse_error")
        self.assertEqual(payload["error"]["field"], "rubric_file")

    def test_analyze_rejects_invalid_json_and_wrong_media_type(self) -> None:
        status, _, payload = post_json(self.base_url + "/api/analyze", "{oops")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "invalid_request")

        status, _, payload = request_json(
            self.base_url + "/api/analyze",
            headers={"Content-Type": "text/plain"},
            data=b"hello",
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"]["type"], "unsupported_media_type")

    def test_analyze_rejects_oversized_body(self) -> None:
        status, _, payload = post_json(
            self.base_url + "/api/analyze", {"content": "x" * (1_000_001)}
        )
        self.assertEqual(status, 413)
        self.assertEqual(payload["error"]["type"], "payload_too_large")

    # ------------------------------------------------------------------
    # Saved analyses
    # ------------------------------------------------------------------

    def test_analyses_list_and_detail(self) -> None:
        created = self.analyze()[2]["analysis"]
        status, _, payload = self.get("/api/analyses")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["count"], 1)
        item = next(
            row
            for row in payload["analyses"]
            if row["analysis_id"] == created["analysis_id"]
        )
        self.assertEqual(item["exam_id"], "BIO-101-MID")
        self.assertEqual(item["criteria_count"], 4)
        self.assertNotIn("rubric", item)

        status, _, detail = self.get(f"/api/analyses/{created['analysis_id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["analysis"]["analysis_id"], created["analysis_id"])
        self.assertIn("# Rubric Analysis:", detail["markdown"])
        self.assertEqual(
            detail["saved"]["json"], f"analyses/{created['analysis_id']}.json"
        )

    def test_analysis_limit_validation_and_missing_detail(self) -> None:
        status, _, payload = self.get("/api/analyses", {"limit": "0"})
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "invalid_request")

        status, _, payload = self.get("/api/analyses", {"limit": "nope"})
        self.assertEqual(status, 400)

        status, _, payload = self.get("/api/analyses/ANALYSIS-NOPE-12345678")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

        status, _, payload = self.get("/api/analyses/not-an-id")
        self.assertEqual(status, 404)

    # ------------------------------------------------------------------
    # Review gate
    # ------------------------------------------------------------------

    def test_review_approves_clean_analysis_and_writes_audit_copy(self) -> None:
        created = self.analyze()[2]["analysis"]
        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "Ms Rivera", "decision": "approved", "note": ""},
        )
        self.assertEqual(status, 200)
        reviewed = payload["analysis"]
        self.assertEqual(reviewed["review"]["status"], "approved")
        self.assertEqual(reviewed["review"]["decision"], "approved")
        self.assertEqual(reviewed["review"]["reviewer"], "Ms Rivera")
        self.assertIsNone(reviewed["review"]["final_grade"])
        self.assertIsNone(reviewed["grading"]["final_grade"])
        self.assertIn(
            "Explanatory drafts only", reviewed["review"]["approval_scope"]
        )
        self.assertIn("review", payload["saved"])
        audit = (
            self.tmp
            / "var"
            / "reviews"
            / f"{created['analysis_id']}-review.json"
        )
        self.assertTrue(audit.is_file())
        stored = json.loads(
            (
                self.tmp
                / "var"
                / "analyses"
                / f"{created['analysis_id']}.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(stored["review"]["status"], "approved")

    def test_review_blocks_approval_for_critical_mismatches(self) -> None:
        created = self.analyze("mismatch_rubric.json")[2]["analysis"]
        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "Ms Rivera", "decision": "approved"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "review_error")
        self.assertEqual(payload["error"]["field"], "decision")
        self.assertIn("Approval blocked", payload["error"]["message"])

        status, _, detail = self.get(f"/api/analyses/{created['analysis_id']}")
        self.assertEqual(status, 200)
        self.assertEqual(
            detail["analysis"]["review"]["status"], "pending_human_review"
        )

    def test_review_requires_note_for_warnings_then_approves(self) -> None:
        created = self.analyze_warning_only()[2]["analysis"]
        self.assertGreater(created["mismatches"]["warning_count"], 0)
        self.assertEqual(created["mismatches"]["critical_count"], 0)

        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "Ms Rivera", "decision": "approved"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "review_error")
        self.assertEqual(payload["error"]["field"], "note")

        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {
                "reviewer": "Ms Rivera",
                "decision": "approved",
                "note": "Warnings reviewed and accepted.",
            },
        )
        self.assertEqual(status, 200)
        reviewed = payload["analysis"]["review"]
        self.assertEqual(reviewed["status"], "approved")
        self.assertTrue(reviewed["acknowledged_warning_codes"])

    def test_review_rejects_invalid_decision_and_reviewer(self) -> None:
        created = self.analyze()[2]["analysis"]
        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "Ms Rivera", "decision": "maybe"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "review_error")
        self.assertEqual(payload["error"]["field"], "decision")

        status, _, payload = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "A", "decision": "approved"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["field"], "reviewer")

    def test_review_rejects_second_decision_with_conflict(self) -> None:
        created = self.analyze()[2]["analysis"]
        url = self.base_url + f"/api/analyses/{created['analysis_id']}/review"
        first = post_json(
            self.base_url + f"/api/analyses/{created['analysis_id']}/review",
            {"reviewer": "Ms Rivera", "decision": "approved"},
        )
        self.assertEqual(first[0], 200)

        status, _, payload = post_json(
            url, {"reviewer": "Ms Rivera", "decision": "rejected", "note": "Changed."}
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"]["type"], "review_error")
        self.assertIn("already been reviewed", payload["error"]["message"])

    # ------------------------------------------------------------------
    # Hosting and routing
    # ------------------------------------------------------------------

    def test_unknown_api_route_returns_json_404(self) -> None:
        status, _, payload = self.get("/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

    def test_static_hosting_asset_content_type_and_spa_fallback(self) -> None:
        status, headers, body = request(self.base_url + "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Rubric Lens", body)
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

        status, headers, body = request(self.base_url + "/assets/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers.get("Content-Type", ""))
        self.assertIn(b"rubric lens", body)

        status, _, body = request(self.base_url + "/analyses/ANALYSIS-BIO-101-MID")
        self.assertEqual(status, 200)
        self.assertIn(b"Rubric Lens", body)

        status, _, payload = self.get("/assets/missing.js")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

    def test_static_hosting_reports_missing_frontend_build(self) -> None:
        (self.static_dir / "index.html").unlink()
        status, _, payload = self.get("/")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "frontend_not_built")

    def test_cors_allows_only_local_vite_origin(self) -> None:
        status, headers, _ = self.get(
            "/api/health", headers={"Origin": "http://localhost:5177"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            headers.get("Access-Control-Allow-Origin"), "http://localhost:5177"
        )

        status, headers, _ = self.get(
            "/api/health", headers={"Origin": "https://example.com"}
        )
        self.assertEqual(status, 200)
        self.assertNotIn("Access-Control-Allow-Origin", headers)


if __name__ == "__main__":
    unittest.main()
