# BriefReady — Security & Privacy Architecture

## 1. Ephemeral Zero-Storage Privacy Model
- Pasted client requests are processed strictly in memory for the duration of the HTTP request and are **never written to disk, databases, or server logs**.
- Browser-side draft saving is strictly opt-in (`localStorage`) and includes a one-click **Wipe All Local Data** button.

## 2. Automated PII Warning Scanner
- `backend/security.py:detect_pii()` scans pasted text for email addresses, phone numbers, URLs, and 13–16 digit numeric identifiers, alerting the freelancer before exporting or sharing a draft brief externally.

## 3. Defense-in-Depth Web Security Controls
- **Strict HTTP Headers:** `Content-Security-Policy` (`default-src 'self'; script-src 'self'; frame-ancestors 'none'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cache-Control: no-store` on API routes.
- **XSS Prevention:** All dynamic content in `frontend/js/app.js` passes through strict HTML entity escaping (`escapeHtml`) or uses `textContent` / `.value`.
- **Rate Limiting:** Thread-safe sliding-window per-IP limiter (`60 req / 60s` default) returning `429 Too Many Requests` with `Retry-After`.
- **Input & Payload Guards:** Strict `application/json` validation (`415`), `64 KB` body size cap (`413`), `15,000` char text cap (`400`), and control-character stripping.
- **Path Traversal Protection:** Static file resolution normalizes URL-encoded paths, blocks `..`, `\`, and null bytes, and enforces `Path.relative_to(FRONTEND_DIR)`.
