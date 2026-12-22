"""Unit tests for BriefReady security & privacy utilities."""

import tempfile
import unittest
from pathlib import Path

from backend.security import (
    SlidingWindowRateLimiter,
    detect_pii,
    safe_static_path,
    sanitize_request_text,
    validate_cors_origin,
)


class TestSecurityUtilities(unittest.TestCase):
    def test_sanitize_request_text_validation(self):
        _, err_empty = sanitize_request_text("   ", 15000)
        self.assertIsNotNone(err_empty)

        _, err_short = sanitize_request_text("hi", 15000)
        self.assertIsNotNone(err_short)

        _, err_long = sanitize_request_text("a" * 200, 100)
        self.assertIsNotNone(err_long)

        cleaned, err_ok = sanitize_request_text("Build\x00 a website\r\nsoon!", 15000)
        self.assertIsNone(err_ok)
        self.assertEqual(cleaned, "Build a website\nsoon!")

    def test_pii_detection(self):
        sample = (
            "Email me at founder@example.com or call +1 555-234-5678. "
            "Staging link: https://staging.example.com/secret"
        )
        result = detect_pii(sample)
        self.assertTrue(result["has_pii"])
        types = {f["type"] for f in result["findings"]}
        self.assertIn("email", types)
        self.assertIn("phone", types)
        self.assertIn("url", types)

        clean = detect_pii("Build a 5-page marketing website in React by May 15.")
        self.assertFalse(clean["has_pii"])

    def test_rate_limiter_enforces_limit(self):
        limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
        for _ in range(3):
            ok, _, _ = limiter.allow("10.0.0.1")
            self.assertTrue(ok)
        ok, rem, retry = limiter.allow("10.0.0.1")
        self.assertFalse(ok)
        self.assertEqual(rem, 0)
        self.assertGreaterEqual(retry, 1)

        # Different IP still allowed
        ok_other, _, _ = limiter.allow("10.0.0.2")
        self.assertTrue(ok_other)

    def test_safe_static_path_blocks_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "index.html").write_text("<h1>OK</h1>", encoding="utf-8")
            self.assertIsNotNone(safe_static_path(root, "/"))
            self.assertIsNotNone(safe_static_path(root, "/index.html"))
            self.assertIsNone(safe_static_path(root, "/../../etc/passwd"))
            self.assertIsNone(safe_static_path(root, "/%2e%2e/%2e%2e/etc/passwd"))
            self.assertIsNone(safe_static_path(root, "/index.html\x00.png"))
            self.assertIsNone(safe_static_path(root, r"/..\secret.txt"))

    def test_cors_origin_validation(self):
        allowed = ("http://localhost:8000", "http://127.0.0.1:8000")
        self.assertEqual(validate_cors_origin("http://localhost:8000", allowed), "http://localhost:8000")
        self.assertIsNone(validate_cors_origin("https://evil.example", allowed))
        self.assertEqual(validate_cors_origin("https://any.example", ("*",)), "https://any.example")


if __name__ == "__main__":
    unittest.main()
