# BriefReady — Technical Architecture

## System Overview

BriefReady uses a clean, self-contained **Client–Server WSGI architecture** designed for maximum reliability, zero setup friction during judging, and strict grounding guarantees:

```
Browser (Vanilla HTML/CSS/ES6 JS — Zero CDN dependencies)
   │  HTTPS / HTTP JSON
   ▼
backend/server.py (PEP 3333 WSGI Application + Security Middleware)
   ├── backend/security.py      (CSP/Headers, IP Rate Limiter, Payload Guard, PII Scan, Path Safety)
   ├── backend/engine/
   │     ├── extractor.py       (Deterministic Extractor + Grounding Verifier + Reply Diff + MD Export)
   │     ├── vague_terms.py     (12-Category Curated Vague Phrase Lexicon)
   │     ├── ai_enhancer.py     (Optional BYOK OpenAI/Gemini adapter — disabled by default)
   │     └── samples.py         (5 Realistic Demo Requests)
   └── frontend/                (Static SPA served safely under strict CSP)
```

## REST API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service status, version, team info, grounding mode, stateless privacy flag |
| `GET` | `/api/samples` | 5 realistic demo requests across Email, WhatsApp, Slack, and DM |
| `POST` | `/api/analyze` | Runs grounded extraction, vague-term flagging, missing-decision audit, and PII scan |
| `POST` | `/api/compare` | Compares initial request vs. initial + client reply and computes readiness delta |
| `POST` | `/api/export/markdown` | Generates clean client-ready Markdown from the current edited brief |

## Why Deterministic Grounding First?

1. **Zero Hallucination by Construction:** Every `Confirmed` and `Unclear` item passes `verify_grounding()` verifying exact `[start, end]` substring offsets in the original text.
2. **100% Offline & Judge-Proof Reliability:** Never fails due to expired API keys, rate-limited LLM tiers, or network hiccups.
3. **Optional BYOK AI Compatibility:** If a team sets `BRIEFREADY_AI_PROVIDER` + `BRIEFREADY_AI_API_KEY`, AI proposals still pass through `verify_grounding()` and any ungrounded claim is automatically rejected and logged in `grounding_audit.rejected_ungrounded_ai_claims`.
