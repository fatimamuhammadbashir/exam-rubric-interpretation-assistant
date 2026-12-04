"""Local web server for the Rubric Lens browser application.

The existing deterministic loader, validator, analyzer, renderer, review gate,
and storage helpers are reused unchanged through :mod:`src.service`. This
module only adds a small JSON API, optional static hosting for the built React
app, and the safety headers expected by a local browser client.
"""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .errors import ReviewError, RubricAssistantError, StorageError
from .service import ANALYSIS_ID_RE, RubricService

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "frontend" / "dist"
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5177",
    "http://127.0.0.1:5177",
)
MAX_BODY_BYTES = 1_000_000
REVIEW_DECISIONS = ("approved", "changes_requested", "rejected")

SERVICE_NAME = "exam-rubric-interpretation-assistant"
APPROVAL_SCOPE = "Explanatory drafts only; no final grade is authorized."

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

STATIC_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)


class HttpError(Exception):
    """An HTTP failure raised by the request handler itself."""

    def __init__(self, status: int, error_type: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.error_type = error_type
        self.message = message


def _as_int(value: str, name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number.") from None


class RubricHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address,
        service: RubricService,
        *,
        static_dir: str | Path | None = None,
        cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
    ) -> None:
        super().__init__(address, WebHandler)
        self.service = service
        self.static_dir = Path(static_dir) if static_dir else DEFAULT_STATIC_DIR
        self.cors_origins = set(cors_origins)


class WebHandler(BaseHTTPRequestHandler):
    server_version = f"RubricLens/{__version__}"

    @property
    def app_server(self) -> RubricHTTPServer:
        return self.server  # type: ignore[return-value]

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    # ------------------------------------------------------------------
    # HTTP entry points
    # ------------------------------------------------------------------

    def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib naming
        self.send_response(204)
        self._cors_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        params = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if path == "/api" or path.startswith("/api/"):
                api_path = path[4:].rstrip("/") or "/"
                self._handle_api_get(api_path, params)
                return
            self._serve_static(path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except StorageError as exc:
            status = 404 if self._is_missing(exc) else 400
            self._app_error(status, exc)
        except RubricAssistantError as exc:
            self._app_error(400, exc)
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if not (path == "/api" or path.startswith("/api/")):
                self._error(404, "not_found", "Unknown API endpoint.")
                return
            api_path = path[4:].rstrip("/") or "/"
            self._handle_api_post(api_path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except ReviewError as exc:
            status = 409 if self._is_already_reviewed(exc) else 400
            self._app_error(status, exc)
        except StorageError as exc:
            status = 404 if self._is_missing(exc) else 400
            self._app_error(status, exc)
        except RubricAssistantError as exc:
            self._app_error(400, exc)
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    # ------------------------------------------------------------------
    # API reads
    # ------------------------------------------------------------------

    def _handle_api_get(self, path: str, params: dict) -> None:
        service = self.app_server.service

        if path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": SERVICE_NAME,
                    "version": __version__,
                    **service.counts(),
                },
            )
            return

        if path == "/meta":
            config = service.config
            self._send_json(
                200,
                {
                    "service": SERVICE_NAME,
                    "app": "Rubric Lens",
                    "version": __version__,
                    "input": {
                        "allowed_extensions": config["input"]["allowed_extensions"],
                        "max_file_bytes": config["input"]["max_file_bytes"],
                    },
                    "validation": {
                        "weight_tolerance_percent": config["validation"][
                            "weight_tolerance_percent"
                        ],
                    },
                    "review": {
                        "decisions": list(REVIEW_DECISIONS),
                        "approval_scope": APPROVAL_SCOPE,
                        "final_grade": None,
                    },
                    "samples": service.list_samples(),
                    "counts": service.counts(),
                },
            )
            return

        if path == "/rubrics":
            samples = service.list_samples()
            self._send_json(200, {"count": len(samples), "rubrics": samples})
            return

        if path.startswith("/rubrics/"):
            sample_id = path[len("/rubrics/") :]
            if not sample_id or "/" in sample_id:
                self._error(404, "not_found", "Unknown sample rubric.")
                return
            try:
                sample = service.get_sample(sample_id)
            except StorageError:
                self._error(404, "not_found", f"Unknown sample rubric: {sample_id}")
                return
            self._send_json(200, sample)
            return

        if path == "/analyses":
            limit = 50
            if "limit" in params:
                limit = _as_int(params["limit"][0], "limit")
                if limit < 1 or limit > 200:
                    raise ValueError("limit must be between 1 and 200.")
            analyses = service.list_analyses(limit=limit)
            self._send_json(200, {"count": len(analyses), "analyses": analyses})
            return

        if path.startswith("/analyses/"):
            analysis_id = path[len("/analyses/") :]
            if not ANALYSIS_ID_RE.match(analysis_id):
                self._error(404, "not_found", "Saved analysis not found.")
                return
            try:
                analysis = service.get_analysis(analysis_id)
            except StorageError:
                self._error(404, "not_found", "Saved analysis not found.")
                return
            self._send_json(
                200,
                {
                    "analysis": analysis,
                    "markdown": service.analysis_markdown(analysis),
                    "saved": service.saved_paths(analysis),
                },
            )
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    # ------------------------------------------------------------------
    # API writes
    # ------------------------------------------------------------------

    def _handle_api_post(self, path: str) -> None:
        service = self.app_server.service

        if path == "/analyze":
            payload = self._read_json()
            content = payload.get("content")
            filename = payload.get("filename", "pasted-rubric.json")
            rubric_id = payload.get("rubric_id")

            if rubric_id is not None:
                if not isinstance(rubric_id, str) or not rubric_id.strip():
                    raise HttpError(
                        400, "invalid_request", "rubric_id must be a non-empty string."
                    )
                try:
                    sample = service.get_sample(rubric_id.strip())
                except StorageError:
                    raise HttpError(
                        404, "not_found", f"Unknown sample rubric: {rubric_id}"
                    ) from None
                if content is None:
                    content = sample["content"]
                if payload.get("filename") is None:
                    filename = sample["filename"]

            if not isinstance(content, str):
                raise HttpError(
                    400,
                    "invalid_request",
                    "content must be a string containing the rubric text.",
                )
            if not isinstance(filename, str) or not filename.strip():
                raise HttpError(
                    400,
                    "invalid_request",
                    "filename must be a non-empty string when provided.",
                )

            analysis, path = service.analyze_content(
                content, filename=filename.strip()
            )
            self._send_json(
                201,
                {
                    "analysis": analysis,
                    "markdown": service.analysis_markdown(analysis),
                    "saved": service.saved_paths(analysis),
                },
            )
            return

        if path.startswith("/analyses/") and path.endswith("/review"):
            analysis_id = path[len("/analyses/") : -len("/review")].strip("/")
            if not ANALYSIS_ID_RE.match(analysis_id):
                self._error(404, "not_found", "Saved analysis not found.")
                return
            payload = self._read_json()
            reviewer = payload.get("reviewer")
            decision = payload.get("decision")
            note = payload.get("note", "")
            if not isinstance(reviewer, str) or not reviewer.strip():
                raise HttpError(
                    400, "invalid_request", "reviewer must be a non-empty string."
                )
            if not isinstance(decision, str) or not decision.strip():
                raise HttpError(
                    400, "invalid_request", "decision must be a non-empty string."
                )
            if note is None:
                note = ""
            if not isinstance(note, str):
                raise HttpError(400, "invalid_request", "note must be a string.")

            reviewed = service.review_saved_analysis(
                analysis_id,
                reviewer=reviewer.strip(),
                decision=decision.strip(),
                note=note,
            )
            self._send_json(
                200,
                {
                    "analysis": reviewed,
                    "markdown": service.analysis_markdown(reviewed),
                    "saved": service.saved_paths(reviewed),
                },
            )
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    # ------------------------------------------------------------------
    # Request body
    # ------------------------------------------------------------------

    def _read_json(self) -> dict:
        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            raise HttpError(
                415,
                "unsupported_media_type",
                "Content-Type must be application/json.",
            )
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise HttpError(411, "length_required", "Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError:
            raise HttpError(400, "invalid_request", "Invalid Content-Length.") from None
        if length < 1:
            raise HttpError(400, "invalid_request", "Request body must not be empty.")
        if length > MAX_BODY_BYTES:
            raise HttpError(413, "payload_too_large", "Request body is too large.")
        body = self.rfile.read(length)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise HttpError(400, "invalid_request", "Request body must be UTF-8.") from None
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            raise HttpError(400, "invalid_request", "Request body is not valid JSON.") from None
        if not isinstance(payload, dict):
            raise HttpError(400, "invalid_request", "Request body must be a JSON object.")
        return payload

    # ------------------------------------------------------------------
    # Responses
    # ------------------------------------------------------------------

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, error_type: str, message: str) -> None:
        self._send_json(
            status, {"error": {"type": error_type, "message": message}}
        )

    def _app_error(self, status: int, exc: RubricAssistantError) -> None:
        error: dict[str, object] = {"type": exc.code, "message": exc.message}
        if exc.field:
            error["field"] = exc.field
        if exc.details:
            error["details"] = exc.details
        self._send_json(status, {"error": error})

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin")
        if origin and origin in self.app_server.cors_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    # ------------------------------------------------------------------
    # Static hosting
    # ------------------------------------------------------------------

    def _serve_static(self, path: str) -> None:
        static_dir = self.app_server.static_dir
        index = static_dir / "index.html"
        if not index.exists():
            self._error(
                404,
                "frontend_not_built",
                (
                    "Frontend build not found. Run 'npm install' and "
                    "'npm run build' inside frontend/, or use 'npm run dev'."
                ),
            )
            return

        relative = path.lstrip("/")
        candidate = (static_dir / relative).resolve() if relative else index.resolve()
        try:
            candidate.relative_to(static_dir.resolve())
        except ValueError:
            candidate = index.resolve()

        if candidate.is_file():
            self._send_file(candidate)
            return
        if Path(relative).suffix:
            self._error(404, "not_found", "Static file not found.")
            return
        self._send_file(index.resolve())

    def _send_file(self, path: Path) -> None:
        try:
            body = path.read_bytes()
        except OSError as exc:
            self._error(500, "static_error", str(exc))
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if content_type.startswith("text/html"):
            self.send_header("Content-Security-Policy", STATIC_CSP)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    # ------------------------------------------------------------------
    # Small helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_missing(exc: StorageError) -> bool:
        return "not found" in exc.message.casefold()

    @staticmethod
    def _is_already_reviewed(exc: ReviewError) -> bool:
        return "already been reviewed" in exc.message.casefold()


def create_web_server(
    service: RubricService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
) -> RubricHTTPServer:
    return RubricHTTPServer(
        (host, port),
        service,
        static_dir=static_dir,
        cors_origins=cors_origins,
    )


def run_web_server(
    service: RubricService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
) -> int:
    server = create_web_server(
        service,
        host=host,
        port=port,
        static_dir=static_dir,
    )
    actual_host, actual_port = server.server_address[:2]
    print(f"Rubric Lens browser app: http://{actual_host}:{actual_port}")
    print(f"Frontend build: {server.static_dir}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
    return 0
