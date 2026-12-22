"""
Optional BYOK (Bring Your Own Key) AI Enhancement Adapter.

Disabled by default (BRIEFREADY_AI_PROVIDER=none) so BriefReady runs 100% locally
with zero API keys or external calls. When enabled, every AI-proposed Confirmed or
Unclear item MUST still pass verify_grounding() in extractor.py — preventing
silent hallucinations.
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, List

from ..config import settings


SYSTEM_PROMPT = (
    "You are a strict software project brief auditor. Extract ONLY explicit requirements "
    "or vague phrases from the user's message. Return strict JSON array of objects with keys: "
    "status ('Confirmed' or 'Unclear'), category, title, detail, quote (MUST be an exact "
    "verbatim substring of the input), severity ('High'|'Medium'|'Low'), suggested_question. "
    "Never invent details that are not verbatim in the text."
)


def fetch_optional_ai_suggestions(raw_text: str) -> List[Dict[str, Any]]:
    """Fetch optional AI items if configured; fail gracefully to deterministic mode."""
    if not settings.ai_api_key or settings.ai_provider not in ("openai", "gemini"):
        return []

    try:
        if settings.ai_provider == "openai":
            return _call_openai(raw_text)
        if settings.ai_provider == "gemini":
            return _call_gemini(raw_text)
    except Exception:
        return []
    return []


def _call_openai(raw_text: str) -> List[Dict[str, Any]]:
    model = settings.ai_model or "gpt-4o-mini"
    payload = {
        "model": model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": raw_text},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.ai_api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    return _safe_parse_json_list(content)


def _call_gemini(raw_text: str) -> List[Dict[str, Any]]:
    model = settings.ai_model or "gemini-2.0-flash"
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={settings.ai_api_key}"
    )
    payload = {
        "contents": [
            {"parts": [{"text": f"{SYSTEM_PROMPT}\n\nProject Request:\n{raw_text}"}]}
        ],
        "generationConfig": {"temperature": 0.0},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["candidates"][0]["content"]["parts"][0]["text"]
    return _safe_parse_json_list(content)


def _safe_parse_json_list(raw_content: str) -> List[Dict[str, Any]]:
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    parsed = json.loads(cleaned)
    if isinstance(parsed, list):
        return [x for x in parsed if isinstance(x, dict)]
    return []
