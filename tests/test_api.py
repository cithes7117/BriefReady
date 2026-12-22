"""End-to-end HTTP integration tests for BriefReady server, APIs, and security headers."""

import json
import threading
import unittest
import urllib.error
import urllib.request

from backend.security import SlidingWindowRateLimiter
from backend.server import BriefReadyWSGIApp, create_server


class TestBriefReadyAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = BriefReadyWSGIApp(rate_limiter=SlidingWindowRateLimiter(max_requests=100, window_seconds=60))
        cls.server = create_server(host="127.0.0.1", port=0, app=cls.app)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, method: str, path: str, body=None, content_type="application/json"):
        data = None
        headers = {}
        if body is not None:
            data = json.dumps(body).encode("utf-8") if isinstance(body, dict) else body
            headers["Content-Type"] = content_type
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers.items()), resp.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers.items()), e.read()

    def test_frontend_static_assets_and_security_headers(self):
        for path, expected_ct in (
            ("/", "text/html"),
            ("/css/styles.css", "text/css"),
            ("/js/app.js", "javascript"),
            ("/favicon.svg", "image/svg+xml"),
        ):
            status, headers, raw = self._req("GET", path)
            self.assertEqual(status, 200, f"Failed GET {path}")
            self.assertIn(expected_ct, headers.get("Content-Type", ""))
            self.assertGreater(len(raw), 50)
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(headers.get("X-Frame-Options"), "DENY")
            self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))

    def test_path_traversal_blocked(self):
        status, _, _ = self._req("GET", "/%2e%2e/backend/config.py")
        self.assertEqual(status, 404)

    def test_health_and_samples(self):
        status, headers, raw = self._req("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-store, max-age=0")
        payload = json.loads(raw)
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["stateless_privacy"])

        status, _, raw = self._req("GET", "/api/samples")
        self.assertEqual(status, 200)
        samples = json.loads(raw)["samples"]
        self.assertGreaterEqual(len(samples), 5)

    def test_analyze_compare_and_markdown_workflow(self):
        # 1. Analyze
        status, _, raw = self._req(
            "POST",
            "/api/analyze",
            {
                "request_text": (
                    "Hi, please build a modern website quickly for our bakery. "
                    "Email client@bakery.com with an affordable quote ASAP."
                )
            },
        )
        self.assertEqual(status, 200)
        res = json.loads(raw)
        self.assertTrue(res["privacy"]["has_pii"])
        self.assertGreaterEqual(len(res["unclear"]), 4)
        self.assertGreaterEqual(len(res["missing"]), 5)

        # 2. Compare with follow-up reply
        status, _, raw = self._req(
            "POST",
            "/api/compare",
            {
                "original_request": res["original_request"],
                "client_reply": "We need 4 pages (Home, Menu, About, Contact), budget $1,500, launch by June 15.",
            },
        )
        self.assertEqual(status, 200)
        diff = json.loads(raw)
        self.assertGreater(diff["score_delta"], 0)
        self.assertGreaterEqual(len(diff["resolved_gaps"]), 2)

        # 3. Export Markdown
        status, _, raw = self._req(
            "POST",
            "/api/export/markdown",
            {**diff["updated_review"], "project_title": "Bakery Website Brief"},
        )
        self.assertEqual(status, 200)
        md = json.loads(raw)["markdown"]
        self.assertIn("# Bakery Website Brief", md)

    def test_security_error_codes(self):
        # Wrong Content-Type -> 415
        status, _, _ = self._req("POST", "/api/analyze", b'{"request_text":"hello world"}', content_type="text/plain")
        self.assertEqual(status, 415)

        # Malformed JSON -> 400
        status, _, _ = self._req("POST", "/api/analyze", b"{bad json", content_type="application/json")
        self.assertEqual(status, 400)

        # Oversized body -> 413
        huge = json.dumps({"request_text": "x" * 70000}).encode("utf-8")
        status, _, _ = self._req("POST", "/api/analyze", huge, content_type="application/json")
        self.assertEqual(status, 413)

        # XSS payload treated strictly as plain data, never executed
        xss_text = '<script>alert("xss")</script> Build a modern website quickly.'
        status, _, raw = self._req("POST", "/api/analyze", {"request_text": xss_text})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["original_request"], xss_text)

    def test_rate_limiting_returns_429(self):
        strict_app = BriefReadyWSGIApp(rate_limiter=SlidingWindowRateLimiter(max_requests=2, window_seconds=60))
        srv = create_server(host="127.0.0.1", port=0, app=strict_app)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{port}/api/health"
            for _ in range(2):
                with urllib.request.urlopen(url, timeout=3) as resp:
                    self.assertEqual(resp.status, 200)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(url, timeout=3)
            self.assertEqual(ctx.exception.code, 429)
            self.assertIsNotNone(ctx.exception.headers.get("Retry-After"))
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
