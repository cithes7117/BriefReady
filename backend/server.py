"""
BriefReady Web Application Server (PEP 3333 WSGI + Built-in Threaded Server).

Zero mandatory third-party runtime dependencies for local execution; fully compatible
with Gunicorn / Waitress / Docker in production.
"""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from pathlib import Path
from socketserver import ThreadingMixIn
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

from .config import settings
from .engine.ai_enhancer import fetch_optional_ai_suggestions
from .engine.extractor import analyze_request, compare_with_followup, render_markdown_export
from .engine.samples import SAMPLES
from .security import (
    SECURITY_HEADERS,
    SlidingWindowRateLimiter,
    detect_pii,
    safe_static_path,
    sanitize_request_text,
    validate_cors_origin,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class BriefReadyWSGIApp:
    """Thread-safe WSGI application serving REST APIs and static frontend assets."""

    def __init__(self, rate_limiter: Optional[SlidingWindowRateLimiter] = None) -> None:
        self.rate_limiter = rate_limiter or SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_requests,
            window_seconds=settings.rate_limit_window_sec,
        )

    def _client_ip(self, environ: Dict[str, Any]) -> str:
        forwarded = environ.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return str(environ.get("REMOTE_ADDR", "127.0.0.1"))

    def _base_headers(self, origin: Optional[str], is_api: bool = False) -> List[Tuple[str, str]]:
        headers = list(SECURITY_HEADERS.items())
        if is_api:
            headers.append(("Cache-Control", "no-store, max-age=0"))
        else:
            headers.append(("Cache-Control", "no-cache"))

        allowed_origin = validate_cors_origin(origin, settings.allowed_origins)
        if allowed_origin:
            headers.append(("Access-Control-Allow-Origin", allowed_origin))
            headers.append(("Vary", "Origin"))
            headers.append(("Access-Control-Allow-Methods", "GET, POST, OPTIONS"))
            headers.append(("Access-Control-Allow-Headers", "Content-Type"))
        return headers

    def _json_response(
        self,
        start_response: Callable,
        status: HTTPStatus,
        payload: Dict[str, Any],
        origin: Optional[str] = None,
        extra_headers: Optional[List[Tuple[str, str]]] = None,
    ) -> Iterable[bytes]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = self._base_headers(origin, is_api=True)
        headers.append(("Content-Type", "application/json; charset=utf-8"))
        headers.append(("Content-Length", str(len(body))))
        if extra_headers:
            headers.extend(extra_headers)
        start_response(f"{status.value} {status.phrase}", headers)
        return [body]

    def _read_json_body(
        self, environ: Dict[str, Any]
    ) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[HTTPStatus, str]]]:
        content_type = str(environ.get("CONTENT_TYPE", "")).lower()
        if "application/json" not in content_type:
            return None, (
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                "Content-Type must be application/json.",
            )

        try:
            length = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            return None, (HTTPStatus.BAD_REQUEST, "Invalid Content-Length header.")

        if length <= 0:
            return None, (HTTPStatus.BAD_REQUEST, "Request body cannot be empty.")
        if length > settings.max_body_bytes:
            return None, (
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                f"Payload exceeds maximum allowed size ({settings.max_body_bytes:,} bytes).",
            )

        raw = environ["wsgi.input"].read(length)
        if len(raw) > settings.max_body_bytes:
            return None, (HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Payload too large.")

        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, (HTTPStatus.BAD_REQUEST, "Malformed JSON payload.")

        if not isinstance(parsed, dict):
            return None, (HTTPStatus.BAD_REQUEST, "JSON body must be an object.")
        return parsed, None

    def __call__(self, environ: Dict[str, Any], start_response: Callable) -> Iterable[bytes]:
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()
        path = str(environ.get("PATH_INFO", "/"))
        origin = environ.get("HTTP_ORIGIN")

        if method == "OPTIONS":
            headers = self._base_headers(origin, is_api=True)
            headers.append(("Content-Length", "0"))
            start_response("204 No Content", headers)
            return [b""]

        if path.startswith("/api/"):
            allowed, remaining, retry_after = self.rate_limiter.allow(self._client_ip(environ))
            rate_headers = [
                ("X-RateLimit-Limit", str(self.rate_limiter.max_requests)),
                ("X-RateLimit-Remaining", str(remaining)),
            ]
            if not allowed:
                rate_headers.append(("Retry-After", str(retry_after)))
                return self._json_response(
                    start_response,
                    HTTPStatus.TOO_MANY_REQUESTS,
                    {"error": f"Rate limit exceeded. Please retry in {retry_after} seconds."},
                    origin=origin,
                    extra_headers=rate_headers,
                )

            return self._handle_api(method, path, environ, start_response, origin, rate_headers)

        if method not in ("GET", "HEAD"):
            return self._json_response(
                start_response,
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"error": "Method not allowed."},
                origin=origin,
            )

        return self._serve_static(path, method, start_response, origin)

    def _handle_api(
        self,
        method: str,
        path: str,
        environ: Dict[str, Any],
        start_response: Callable,
        origin: Optional[str],
        rate_headers: List[Tuple[str, str]],
    ) -> Iterable[bytes]:
        if path == "/api/health" and method == "GET":
            return self._json_response(
                start_response,
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "app": settings.app_name,
                    "version": settings.version,
                    "team": settings.team_name,
                    "ai_mode": settings.ai_provider if settings.ai_api_key else "deterministic-offline",
                    "stateless_privacy": True,
                },
                origin=origin,
                extra_headers=rate_headers,
            )

        if path == "/api/samples" and method == "GET":
            return self._json_response(
                start_response,
                HTTPStatus.OK,
                {"samples": SAMPLES},
                origin=origin,
                extra_headers=rate_headers,
            )

        if path == "/api/analyze" and method == "POST":
            body, err = self._read_json_body(environ)
            if err:
                return self._json_response(
                    start_response, err[0], {"error": err[1]}, origin=origin, extra_headers=rate_headers
                )
            assert body is not None
            cleaned, text_err = sanitize_request_text(
                body.get("request_text", ""), settings.max_input_chars
            )
            if text_err:
                return self._json_response(
                    start_response,
                    HTTPStatus.BAD_REQUEST,
                    {"error": text_err},
                    origin=origin,
                    extra_headers=rate_headers,
                )

            ai_items = fetch_optional_ai_suggestions(cleaned)
            result = analyze_request(cleaned, ai_suggestions=ai_items)
            result["privacy"] = detect_pii(cleaned)
            return self._json_response(
                start_response, HTTPStatus.OK, result, origin=origin, extra_headers=rate_headers
            )

        if path == "/api/compare" and method == "POST":
            body, err = self._read_json_body(environ)
            if err:
                return self._json_response(
                    start_response, err[0], {"error": err[1]}, origin=origin, extra_headers=rate_headers
                )
            assert body is not None
            orig_clean, orig_err = sanitize_request_text(
                body.get("original_request", ""), settings.max_input_chars
            )
            if orig_err:
                return self._json_response(
                    start_response,
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"Original request error: {orig_err}"},
                    origin=origin,
                    extra_headers=rate_headers,
                )
            reply_clean, reply_err = sanitize_request_text(
                body.get("client_reply", ""), settings.max_input_chars
            )
            if reply_err:
                return self._json_response(
                    start_response,
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"Client reply error: {reply_err}"},
                    origin=origin,
                    extra_headers=rate_headers,
                )

            diff_result = compare_with_followup(orig_clean, reply_clean)
            diff_result["updated_review"]["privacy"] = detect_pii(
                f"{orig_clean}\n{reply_clean}"
            )
            return self._json_response(
                start_response, HTTPStatus.OK, diff_result, origin=origin, extra_headers=rate_headers
            )

        if path == "/api/export/markdown" and method == "POST":
            body, err = self._read_json_body(environ)
            if err:
                return self._json_response(
                    start_response, err[0], {"error": err[1]}, origin=origin, extra_headers=rate_headers
                )
            assert body is not None
            title = (
                str(body.get("project_title", "Project Brief Draft")).strip()[:120]
                or "Project Brief Draft"
            )
            md = render_markdown_export(body, project_title=title)
            return self._json_response(
                start_response,
                HTTPStatus.OK,
                {"markdown": md, "filename": "briefready-project-brief.md"},
                origin=origin,
                extra_headers=rate_headers,
            )

        return self._json_response(
            start_response,
            HTTPStatus.NOT_FOUND,
            {"error": f"API endpoint '{path}' not found."},
            origin=origin,
            extra_headers=rate_headers,
        )

    def _serve_static(
        self,
        path: str,
        method: str,
        start_response: Callable,
        origin: Optional[str],
    ) -> Iterable[bytes]:
        file_path = safe_static_path(FRONTEND_DIR, path)
        if not file_path:
            return self._json_response(
                start_response,
                HTTPStatus.NOT_FOUND,
                {"error": "Resource not found."},
                origin=origin,
            )

        mime_type, _ = mimetypes.guess_type(str(file_path))
        content_type = mime_type or "application/octet-stream"
        if content_type.startswith(("text/", "application/javascript")):
            content_type = f"{content_type}; charset=utf-8"

        data = file_path.read_bytes()
        headers = self._base_headers(origin, is_api=False)
        headers.append(("Content-Type", content_type))
        headers.append(("Content-Length", str(len(data))))
        start_response("200 OK", headers)
        return [b""] if method == "HEAD" else [data]


class ThreadedWSGIServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True
    allow_reuse_address = True


class QuietWSGIRequestHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        if settings.debug:
            super().log_message(format, *args)


application = BriefReadyWSGIApp()


def create_server(
    host: str = settings.host,
    port: int = settings.port,
    app: Optional[BriefReadyWSGIApp] = None,
) -> ThreadedWSGIServer:
    """Create a threaded WSGI server instance (useful for both local run and tests)."""
    srv = ThreadedWSGIServer((host, port), QuietWSGIRequestHandler)
    srv.set_app(app or application)
    return srv
