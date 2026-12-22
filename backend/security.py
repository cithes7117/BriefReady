"""Security utilities: headers, rate limiting, input validation, PII scanning, path safety."""

from __future__ import annotations

import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Deque, Dict, List, Optional, Tuple
from urllib.parse import unquote


# Standard defense-in-depth HTTP security headers
SECURITY_HEADERS: Dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    ),
}

# Precompiled patterns for input sanitization and PII detection
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\w)"
)
_URL_RE = re.compile(r"\bhttps?://[^\s<>\"']+\b", re.IGNORECASE)
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self._buckets: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()

    def allow(self, client_key: str) -> Tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            if now - self._last_cleanup > self.window_seconds * 2:
                stale_keys = [
                    k for k, dq in self._buckets.items() if not dq or dq[-1] < cutoff
                ]
                for k in stale_keys:
                    del self._buckets[k]
                self._last_cleanup = now

            bucket = self._buckets.setdefault(client_key, deque())
            while bucket and bucket[0] < cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, self.max_requests - len(bucket))
            return True, remaining, 0


def sanitize_request_text(text: str, max_chars: int) -> Tuple[str, Optional[str]]:
    """
    Validate and sanitize raw project request text while preserving exact phrasing
    for verbatim citation and span highlighting.
    Returns (sanitized_text, error_message).
    """
    if not isinstance(text, str):
        return "", "Request text must be a UTF-8 string."

    cleaned = _CONTROL_CHARS_RE.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    stripped = cleaned.strip()

    if not stripped:
        return "", "Please paste a project request before running a review."

    if len(stripped) < 8:
        return "", "The request is too short to analyze (minimum 8 characters)."

    if len(stripped) > max_chars:
        return (
            "",
            f"Input exceeds the maximum allowed length of {max_chars:,} characters.",
        )

    return stripped, None


def detect_pii(text: str) -> Dict[str, object]:
    """
    Detect potentially sensitive contact details or payment numbers in pasted text
    so BriefReady can warn the user before sharing/exporting.
    Never logs or stores raw matches server-side.
    """
    findings: List[Dict[str, object]] = []

    emails = _EMAIL_RE.findall(text)
    if emails:
        findings.append({
            "type": "email",
            "label": "Email address",
            "count": len(emails),
            "advice": "Remove or mask client email addresses before sharing this brief externally.",
        })

    phones = _PHONE_RE.findall(text)
    if phones:
        findings.append({
            "type": "phone",
            "label": "Phone number",
            "count": len(phones),
            "advice": "Mask phone numbers before forwarding the draft brief outside your team.",
        })

    cards = _CARD_RE.findall(text)
    if cards:
        findings.append({
            "type": "sensitive_number",
            "label": "Long numeric identifier / possible card number",
            "count": len(cards),
            "advice": "Never include payment card or account numbers in a project brief.",
        })

    urls = _URL_RE.findall(text)
    if urls:
        findings.append({
            "type": "url",
            "label": "External URL / link",
            "count": len(urls),
            "advice": "Verify shared links do not contain private tokens or staging credentials.",
        })

    return {
        "has_pii": len(findings) > 0,
        "findings": findings,
        "privacy_notice": (
            "Ephemeral processing: BriefReady does not store pasted requests on the server."
        ),
    }


def safe_static_path(static_root: Path, requested_path: str) -> Optional[Path]:
    """Resolve a requested static file path safely and block directory traversal."""
    decoded = unquote(requested_path)
    clean = decoded.split("?", 1)[0].split("#", 1)[0].lstrip("/")
    if not clean:
        clean = "index.html"
    # Reject null bytes, backslashes, or explicit traversal attempts immediately
    if "\x00" in clean or "\\" in clean or ".." in Path(clean).parts:
        return None
    try:
        resolved_root = static_root.resolve()
        candidate = (resolved_root / clean).resolve()
        candidate.relative_to(resolved_root)
        if candidate.is_file():
            return candidate
    except (ValueError, OSError):
        return None
    return None


def validate_cors_origin(origin: Optional[str], allowed_origins: Tuple[str, ...]) -> Optional[str]:
    """Return allowed origin header value if origin is permitted, else None."""
    if not origin:
        return None
    if "*" in allowed_origins:
        return origin
    if origin in allowed_origins:
        return origin
    return None
