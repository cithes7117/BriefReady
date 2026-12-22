"""
BriefReady Grounded Extraction & Brief Review Engine.

Design guarantee:
  1. Never invent requirements, dates, budgets, or deliverables.
  2. Every "Confirmed" and "Unclear" item MUST carry an exact verbatim substring quote
     with verified [start, end] offsets inside the original pasted request.
  3. Unresolved brief fields are explicitly set to "To be confirmed".
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from .vague_terms import VAGUE_TERM_RULES


TO_BE_CONFIRMED = "To be confirmed"

# --- Explicit extraction regexes ---

_PAGE_COUNT_RE = re.compile(
    r"\b(\d{1,2})\s*[-]?\s*(?:pages?|screens?|views?|templates?|sections?)\b",
    re.IGNORECASE,
)

_NAMED_PAGES_RE = re.compile(
    r"\b("
    r"home\s*page|homepage|landing\s*page|about(?:\s*us)?\s*page?|services?\s*page?|"
    r"pricing\s*page?|contact(?:\s*us)?\s*page?|blog(?:\s*page)?|portfolio(?:\s*page)?|"
    r"case\s*stud(?:y|ies)|faq\s*page?|product\s*catalog|shop\s*page|checkout(?:\s*page)?|"
    r"book\s*a\s*demo|waitlist|admin\s*panel|user\s*profile|terms\s*(?:and|&)\s*conditions|"
    r"privacy\s*policy|careers?\s*page?"
    r")\b",
    re.IGNORECASE,
)

_PROJECT_TYPE_RE = re.compile(
    r"\b("
    r"(?:b2b\s+)?(?:marketing\s+)?website|web\s*app(?:lication)?|e-?commerce\s*store|"
    r"(?:shopify|wordpress|webflow)\s*(?:clothing\s*)?(?:store|site|website)|"
    r"(?:fitness|mobile|ios|android)\s*app(?:lication)?|saas\s*(?:waitlist|platform|product)|"
    r"landing\s*page|web\s*portal|online\s*store|company\s*website|portfolio\s*site"
    r")\b",
    re.IGNORECASE,
)

_FEATURE_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("Authentication / Login", re.compile(r"\b(?:user\s+)?(?:login|log\s*in|sign[- ]?up|sign[- ]?in|authentication|oauth|sso|user\s*accounts?)\b", re.I)),
    ("Contact / Lead Form", re.compile(r"\b(?:contact\s*form|lead\s*(?:capture|form)|booking\s*form|inquiry\s*form|quote\s*form|newsletter\s*sign[- ]?up)\b", re.I)),
    ("Payments / Checkout", re.compile(r"\b(?:stripe(?:\s*checkout)?|paypal|razorpay|subscription\s*payments?|payment\s*(?:gateway|processing|integration)|checkout|shopping\s*cart)\b", re.I)),
    ("Search & Filtering", re.compile(r"\b(?:search\s*(?:and|&)\s*filters?|product\s*filters?|faceted\s*search|site\s*search|filtering)\b", re.I)),
    ("Booking / Scheduling", re.compile(r"\b(?:calendly(?:\s*booking\s*widget)?|appointment\s*booking|online\s*order\s*booking\s*widget|booking\s*(?:widget|system|calendar)|demo\s*bookings?|scheduling)\b", re.I)),
    ("CMS / Blog Management", re.compile(r"\b(?:cms(?:\s*blog)?|content\s*management|blog\s*cms|editable\s*blog|headless\s*cms)\b", re.I)),
    ("Analytics & Tracking", re.compile(r"\b(?:google\s*analytics|ga4|plausible|mixpanel|analytics\s*tracking|conversion\s*tracking)\b", re.I)),
    ("CRM / Email Integration", re.compile(r"\b(?:hubspot|salesforce|mailchimp|connected\s*to\s*(?:our\s*)?email|email\s*notifications?)\b", re.I)),
    ("Interactive Calculator / Tool", re.compile(r"\b(?:interactive\s*quote\s*calculator|price\s*calculator|roi\s*calculator|quiz|configurator)\b", re.I)),
    ("Push Notifications", re.compile(r"\b(?:push\s*notifications?|sms\s*alerts?|in-?app\s*notifications?)\b", re.I)),
    ("Dark Mode", re.compile(r"\b(?:dark\s*mode(?:\s*toggle)?|light/dark\s*theme)\b", re.I)),
    ("Workout / Activity Tracking", re.compile(r"\b(?:workout\s*tracking|progress\s*tracking|activity\s*log(?:ging)?)\b", re.I)),
    ("Multilingual / Localization", re.compile(r"\b(?:multi-?lingual|multi-?language|localization|i18n|english\s*and\s*\w+)\b", re.I)),
)

_TECH_PATTERNS: Tuple[Tuple[str, re.Pattern], ...] = (
    ("React", re.compile(r"\breact(?:\.js|js)?\b", re.I)),
    ("Next.js", re.compile(r"\bnext\.?js\b", re.I)),
    ("Vue / Nuxt", re.compile(r"\b(?:vue\.?js|nuxt\.?js?)\b", re.I)),
    ("Angular", re.compile(r"\bangular\b", re.I)),
    ("Tailwind CSS", re.compile(r"\btailwind(?:\s*css)?\b", re.I)),
    ("WordPress", re.compile(r"\bwordpress\b", re.I)),
    ("Shopify", re.compile(r"\bshopify\b", re.I)),
    ("Webflow", re.compile(r"\bwebflow\b", re.I)),
    ("Python / FastAPI / Django", re.compile(r"\b(?:python|fastapi|django|flask)\b", re.I)),
    ("Node.js / Express", re.compile(r"\b(?:node\.?js|express(?:\.js)?)\b", re.I)),
    ("iOS & Android", re.compile(r"\b(?:ios\s*(?:and|&|/)\s*android|ios|android|flutter|react\s*native)\b", re.I)),
    ("Vercel / Netlify / AWS Hosting", re.compile(r"\b(?:hosted\s*on\s*(?:vercel|netlify|aws|gcp|azure|cloudflare|render)|vercel|netlify|aws)\b", re.I)),
)

_MONTH_NAMES = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_EXPLICIT_DATE_RE = re.compile(
    rf"(?:"
    rf"\b(?:by|on|before|launch(?:ing)?\s*(?:on|by)?|deadline(?:\s*is)?(?:\s*on|\s*by)?|review\s*by)\s+"
    rf"(?:{_MONTH_NAMES}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s*\d{{4}})?|\d{{1,2}}\s+{_MONTH_NAMES}(?:,?\s*\d{{4}})?|\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)"
    rf"|\b(?:within|in)\s+\d{{1,2}}\s+(?:business\s+)?(?:days?|weeks?|months?)\b"
    rf"|\b{_MONTH_NAMES}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s*\d{{4}})?\b"
    rf"|\b\d{{4}}-\d{{2}}-\d{{2}}\b"
    rf")",
    re.IGNORECASE,
)

_BUDGET_RE = re.compile(
    r"(?:(?:budget(?:\s*is)?(?:\s*(?:around|about|up\s*to|under|fixed(?:\s*at)?))?\s*[:\-]?\s*)?"
    r"(?:[$€£₹]\s?\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?(?:\s*[-–to]+\s*[$€£₹]?\s?\d[\d,]*(?:\.\d{1,2})?(?:\s*[kK])?)?"
    r"|\b\d[\d,]*(?:\.\d{1,2})?\s*(?:usd|eur|gbp|inr|rs\.?|dollars?)\b)"
    r"(?:\s*fixed)?)",
    re.IGNORECASE,
)

_RESPONSIBILITY_RE = re.compile(
    r"(?:"
    r"\b(?:client|we|our\s+(?:team|marketing\s*team|it\s*team|design\s*team))\s+"
    r"(?:will\s+|already\s+)?(?:provide|provides|supply|supplies|have|own|owns|handle|handles|host|hosts)\s+"
    r"[^.!?\n]{3,95}"
    r")",
    re.IGNORECASE,
)

_REVISIONS_RE = re.compile(
    r"\b(?:\d{1,2}\s+rounds?\s+of\s+revisions?(?:\s+included)?|revisions?\s+included|monthly\s+maintenance|post-?launch\s+support\s+(?:for|of)\s+\d+\s+(?:days?|weeks?|months?))\b",
    re.IGNORECASE,
)

_DOD_RE = re.compile(
    r"(?:"
    r"\b(?:definition\s+of\s+done|acceptance\s+criteria|done\s+when|success\s+criteria)\s*[:\-]?\s*[^.!?\n]{5,180}"
    r"|\blighthouse\s+(?:score|performance)\s+(?:is\s+)?(?:above|>=|>|at\s+least)\s*\d{2,3}\b"
    r"|\bpass(?:es)?\s+(?:mobile(?:/desktop)?\s+)?qa\b"
    r")",
    re.IGNORECASE,
)

_GOAL_RE = re.compile(
    r"(?:"
    r"\b(?:project\s*goal|goal|objective)\s*[:\-]\s*[^.!?\n]{5,160}"
    r"|\bfor\s+(?:our|a|an)\s+[a-z0-9\s&-]{0,40}(?:bakery|store|shop|agency|clinic|startup|restaurant|school|logistics|company|brand|business|clients|students)\b"
    r"|\bto\s+(?:capture|increase|sell|book|manage|track|launch)\s+[^.!?\n]{4,80}"
    r")",
    re.IGNORECASE,
)

_HOSTING_DOMAIN_RE = re.compile(
    r"(?:"
    r"\b(?:we\s+own\s+the\s+domain|domain\s+is\s+(?:already\s+)?(?:owned|purchased|registered)|"
    r"hosted\s+on\s+[a-z0-9._-]+(?:\s+by\s+[^.!?\n]{2,35})?|"
    r"hosting\s+(?:on|via|with)\s+[a-z0-9._-]+)\b"
    r")",
    re.IGNORECASE,
)

_PAGE_LIST_RE = re.compile(
    r"(?:\b\d{1,2}\s*[-]?\s*(?:pages?|page\s+website)\s*(?:[:—–-]\s*|\()\s*([^).!?\n]{4,140})\)?)",
    re.IGNORECASE,
)


def _trim_span(raw: str, start: int, end: int) -> Tuple[str, int, int]:
    """Trim leading/trailing whitespace or punctuation while keeping exact offsets."""
    while start < end and raw[start] in " \t\n\r,;:":
        start += 1
    while end > start and raw[end - 1] in " \t\n\r,;:.":
        end -= 1
    return raw[start:end], start, end


def verify_grounding(
    original_text: str,
    quote: str,
    start: Optional[int] = None,
    end: Optional[int] = None,
) -> Optional[Tuple[str, int, int]]:
    """
    Strict Grounding Verifier:
    Ensures every cited quote is a 100% verbatim substring of original_text.
    Returns (exact_quote, verified_start, verified_end) or None if ungrounded.
    """
    if not quote or not original_text:
        return None

    if start is not None and end is not None and 0 <= start < end <= len(original_text):
        if original_text[start:end] == quote:
            return quote, start, end

    idx = original_text.find(quote)
    if idx != -1:
        return original_text[idx : idx + len(quote)], idx, idx + len(quote)

    lower_idx = original_text.lower().find(quote.lower())
    if lower_idx != -1:
        actual = original_text[lower_idx : lower_idx + len(quote)]
        return actual, lower_idx, lower_idx + len(actual)

    return None


def _dedupe_spans(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = set()
    out = []
    for item in items:
        key = (
            item["status"],
            item["category"],
            str(item.get("quote", "")).strip().lower(),
            item["title"].strip().lower(),
        )
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def analyze_request(
    raw_text: str, ai_suggestions: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """Run full BriefReady review on a single pasted project request."""
    text = raw_text
    confirmed: List[Dict[str, Any]] = []
    unclear: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    counter = 1

    def next_id(prefix: str) -> str:
        nonlocal counter
        cid = f"{prefix}-{counter:02d}"
        counter += 1
        return cid

    def add_confirmed(category: str, title: str, detail: str, start: int, end: int) -> None:
        q, s, e = _trim_span(text, start, end)
        verified = verify_grounding(text, q, s, e)
        if not verified:
            return
        vq, vs, ve = verified
        confirmed.append({
            "id": next_id("CNF"),
            "status": "Confirmed",
            "category": category,
            "title": title,
            "detail": detail,
            "quote": vq,
            "start": vs,
            "end": ve,
            "verified": True,
        })

    # 1a. Project Type / Core Deliverable
    seen_types = set()
    for m in _PROJECT_TYPE_RE.finditer(text):
        label = m.group(1).strip()
        if label.lower() not in seen_types:
            seen_types.add(label.lower())
            add_confirmed(
                "Deliverables",
                f"Project type: {label}",
                f"Explicitly requested deliverable: {label}.",
                m.start(1),
                m.end(1),
            )

    # 1b. Explicit Page / Screen Count & Page List
    confirmed_pages_list: List[str] = []
    for m in _PAGE_LIST_RE.finditer(text):
        add_confirmed(
            "Deliverables",
            "Explicit page scope",
            f"Specific pages listed: {m.group(0).strip()}.",
            m.start(0),
            m.end(0),
        )
        raw_list = m.group(1)
        for part in re.split(r",|\band\b", raw_list):
            p = part.strip(" —–-.")
            if p and len(p) <= 40:
                confirmed_pages_list.append(p)

    if not confirmed_pages_list:
        for m in _PAGE_COUNT_RE.finditer(text):
            add_confirmed(
                "Deliverables",
                f"Explicit quantity: {m.group(0).strip()}",
                f"Client specified exact count: {m.group(0).strip()}.",
                m.start(0),
                m.end(0),
            )

    seen_named_pages = set()
    for m in _NAMED_PAGES_RE.finditer(text):
        pname = m.group(1).strip()
        low = pname.lower()
        if low not in seen_named_pages and not any(low in cp.lower() for cp in confirmed_pages_list):
            seen_named_pages.add(low)
            confirmed_pages_list.append(pname)
            add_confirmed(
                "Deliverables",
                f"Named page/section: {pname}",
                f"Explicitly requested page or section: {pname}.",
                m.start(1),
                m.end(1),
            )

    # 1c. Explicit Functional Features
    confirmed_features: List[str] = []
    for feat_label, pattern in _FEATURE_PATTERNS:
        m = pattern.search(text)
        if m:
            confirmed_features.append(f'{feat_label} ("{m.group(0).strip()}")')
            add_confirmed(
                "Features",
                feat_label,
                f"Explicitly requested capability: {m.group(0).strip()}.",
                m.start(0),
                m.end(0),
            )

    # 1d. Explicit Tech Stack & Platform Constraints
    confirmed_tech: List[str] = []
    for tech_label, pattern in _TECH_PATTERNS:
        m = pattern.search(text)
        if m:
            confirmed_tech.append(tech_label)
            add_confirmed(
                "Constraints",
                f"Platform / Tech: {tech_label}",
                f"Explicitly stated technology or platform: {m.group(0).strip()}.",
                m.start(0),
                m.end(0),
            )

    # 1e. Explicit Dates / Deadlines
    confirmed_dates: List[str] = []
    for m in _EXPLICIT_DATE_RE.finditer(text):
        phrase = m.group(0).strip()
        if phrase.lower() not in [d.lower() for d in confirmed_dates]:
            confirmed_dates.append(phrase)
            add_confirmed(
                "Timeline",
                f"Stated date / timeframe: {phrase}",
                "Explicit calendar date or bounded duration stated in request.",
                m.start(0),
                m.end(0),
            )

    # 1f. Explicit Budget
    confirmed_budgets: List[str] = []
    for m in _BUDGET_RE.finditer(text):
        phrase = m.group(0).strip()
        if any(ch.isdigit() for ch in phrase):
            confirmed_budgets.append(phrase)
            add_confirmed(
                "Constraints",
                f"Stated budget: {phrase}",
                "Explicit numerical budget figure mentioned by client.",
                m.start(0),
                m.end(0),
            )

    # 1g. Explicit Responsibilities & Content Ownership
    confirmed_responsibilities: List[str] = []
    for m in _RESPONSIBILITY_RE.finditer(text):
        phrase = m.group(0).strip()
        if re.search(r"\b(?:later|some\s+(?:content|photos|stuff)|placeholder)\b", phrase, re.I):
            continue
        confirmed_responsibilities.append(phrase)
        add_confirmed(
            "Responsibilities",
            "Stated client responsibility",
            phrase,
            m.start(0),
            m.end(0),
        )

    # 1h. Explicit Domain / Hosting Ownership
    confirmed_hosting: List[str] = []
    for m in _HOSTING_DOMAIN_RE.finditer(text):
        phrase = m.group(0).strip()
        confirmed_hosting.append(phrase)
        add_confirmed(
            "Constraints",
            "Hosting / Domain detail",
            phrase,
            m.start(0),
            m.end(0),
        )

    # 1i. Explicit Revisions / Maintenance
    confirmed_revisions: List[str] = []
    for m in _REVISIONS_RE.finditer(text):
        phrase = m.group(0).strip()
        confirmed_revisions.append(phrase)
        add_confirmed(
            "Constraints",
            f"Revisions / Support: {phrase}",
            f"Explicit revision or support allowance stated: {phrase}.",
            m.start(0),
            m.end(0),
        )

    # 1j. Explicit Definition of Done / Acceptance Criteria
    confirmed_dod: List[str] = []
    for m in _DOD_RE.finditer(text):
        phrase = m.group(0).strip()
        confirmed_dod.append(phrase)
        add_confirmed(
            "Definition of Done",
            "Stated acceptance criterion",
            phrase,
            m.start(0),
            m.end(0),
        )

    # 1k. Explicit Goal / Audience
    confirmed_goals: List[str] = []
    for m in _GOAL_RE.finditer(text):
        phrase = m.group(0).strip()
        if phrase.lower() not in [g.lower() for g in confirmed_goals]:
            confirmed_goals.append(phrase)
            add_confirmed(
                "Goal",
                "Stated project context / goal",
                phrase,
                m.start(0),
                m.end(0),
            )

    # 2. DETECT UNCLEAR / VAGUE PHRASING
    vague_questions_pool: List[Dict[str, Any]] = []
    seen_vague_spans = set()

    for rule in VAGUE_TERM_RULES:
        for m in re.finditer(rule.pattern, text, re.IGNORECASE):
            span_key = (m.start(0), m.end(0))
            if span_key in seen_vague_spans:
                continue
            seen_vague_spans.add(span_key)
            q, s, e = _trim_span(text, m.start(0), m.end(0))
            verified = verify_grounding(text, q, s, e)
            if not verified:
                continue
            vq, vs, ve = verified
            uid = next_id("UNC")
            unclear.append({
                "id": uid,
                "status": "Unclear",
                "category": rule.category,
                "severity": rule.severity,
                "title": f'{rule.display_term}: "{vq}"',
                "detail": rule.why_unclear,
                "quote": vq,
                "start": vs,
                "end": ve,
                "suggested_question": rule.suggested_question,
                "verified": True,
            })
            vague_questions_pool.append({
                "priority": rule.severity,
                "category": rule.category,
                "question": rule.suggested_question,
                "reason": f'Client used vague phrase "{vq}" — {rule.why_unclear}',
                "linked_id": uid,
                "source_quote": vq,
            })

    # 3. OPTIONAL AI SUGGESTIONS (Passed through Strict Grounding Guard)
    ai_rejected_count = 0
    ai_accepted_count = 0
    if ai_suggestions:
        for sug in ai_suggestions:
            status = sug.get("status")
            quote = str(sug.get("quote", "")).strip()
            if status in ("Confirmed", "Unclear"):
                verified = verify_grounding(text, quote)
                if not verified:
                    ai_rejected_count += 1
                    continue
                vq, vs, ve = verified
                ai_accepted_count += 1
                entry = {
                    "id": next_id("CNF" if status == "Confirmed" else "UNC"),
                    "status": status,
                    "category": str(sug.get("category", "Scope"))[:40],
                    "title": str(sug.get("title", vq))[:120],
                    "detail": str(sug.get("detail", ""))[:260],
                    "quote": vq,
                    "start": vs,
                    "end": ve,
                    "verified": True,
                    "source": "ai-verified",
                }
                if status == "Confirmed":
                    confirmed.append(entry)
                else:
                    entry["severity"] = sug.get("severity", "Medium")
                    entry["suggested_question"] = str(sug.get("suggested_question", ""))
                    unclear.append(entry)

    confirmed = _dedupe_spans(confirmed)
    unclear = _dedupe_spans(unclear)

    # 4. DETECT MISSING DECISIONS (9 Essential Brief Dimensions)
    has_pages_scope = bool(confirmed_pages_list or _PAGE_COUNT_RE.search(text))
    has_features = bool(confirmed_features)
    has_timeline = bool(confirmed_dates)
    has_budget = bool(confirmed_budgets)
    has_content_owner = bool(confirmed_responsibilities)
    has_tech_or_hosting = bool(confirmed_tech or confirmed_hosting)
    has_dod = bool(confirmed_dod)
    has_revisions = bool(confirmed_revisions)
    has_goal = bool(confirmed_goals)

    missing_checks = [
        (
            not has_pages_scope,
            "Deliverables",
            "High",
            "Exact page / screen count & sitemap",
            "The request does not define how many pages or screens are in scope or their exact names.",
            "Which exact pages or screens are required for v1 (e.g., Home, About, Services, Pricing, Contact)?",
        ),
        (
            not has_features,
            "Features",
            "High",
            "Specific functional requirements",
            "No concrete interactive features or user workflows are explicitly specified.",
            "What must visitors or users actually be able to do on the site/app (e.g., contact form, booking, payments, login, CMS)?",
        ),
        (
            not has_timeline,
            "Timeline",
            "High",
            "Concrete deadline / launch date",
            "No calendar date or fixed duration is given for review milestones or launch.",
            "What is your target launch date, and are there any fixed event deadlines we must hit?",
        ),
        (
            not has_content_owner,
            "Responsibilities",
            "High",
            "Content, copy & brand asset ownership",
            "It is not confirmed who will write copy, supply photos/logos, or deliver brand assets before build starts.",
            "Who will provide the final text copy, images, and logo/brand assets, and by what date will they be ready?",
        ),
        (
            not has_dod,
            "Definition of Done",
            "High",
            "Definition of Done & acceptance criteria",
            "The request does not state how completion, testing, and final sign-off will be verified.",
            "What exact criteria will confirm the project is complete and ready for sign-off (e.g., mobile QA, form testing, live deployment)?",
        ),
        (
            not has_budget,
            "Budget",
            "Medium",
            "Budget range & commercial terms",
            "No numerical budget, currency, or payment milestone expectation is mentioned.",
            "What budget range and payment milestone structure do you have in mind for this project?",
        ),
        (
            not has_tech_or_hosting,
            "Constraints",
            "Medium",
            "Tech stack, domain & hosting ownership",
            "No platform preference, domain registrar ownership, or hosting responsibility is stated.",
            "Do you have a preferred platform/tech stack, and do you already own the domain and hosting account?",
        ),
        (
            not has_revisions,
            "Constraints",
            "Low",
            "Revision limits & post-launch support",
            "Number of included design/build revision rounds and post-launch maintenance expectations are unstated.",
            "How many rounds of revisions should be included, and do you need ongoing maintenance after launch?",
        ),
        (
            not has_goal,
            "Goal",
            "Medium",
            "Target audience & primary business goal",
            "The primary user audience or measurable business goal of the project is not clearly stated.",
            "Who is the main target audience, and what is the #1 action you want them to take?",
        ),
    ]

    missing_questions_pool: List[Dict[str, Any]] = []
    for is_missing, category, priority, title, detail, question in missing_checks:
        if is_missing:
            mid = next_id("MIS")
            missing.append({
                "id": mid,
                "status": "Missing",
                "category": category,
                "priority": priority,
                "title": title,
                "detail": detail,
                "quote": None,
                "suggested_question": question,
            })
            missing_questions_pool.append({
                "priority": priority,
                "category": category,
                "question": question,
                "reason": detail,
                "linked_id": mid,
                "source_quote": None,
            })

    # 5. BUILD EDITABLE BRIEF (Confirmed details ONLY; else "To be confirmed")
    def _join_or_tbc(values: List[str]) -> str:
        clean = [v.strip() for v in values if v and v.strip()]
        if not clean:
            return TO_BE_CONFIRMED
        seen = set()
        uniq = []
        for c in clean:
            if c.lower() not in seen:
                seen.add(c.lower())
                uniq.append(c)
        return "; ".join(uniq)

    project_types = [
        c["title"].replace("Project type: ", "")
        for c in confirmed
        if c["title"].startswith("Project type:")
    ]
    page_summary_parts = []
    if confirmed_pages_list:
        page_summary_parts.append(", ".join(dict.fromkeys(confirmed_pages_list)))
    else:
        for m in _PAGE_COUNT_RE.finditer(text):
            page_summary_parts.append(m.group(0).strip())

    editable_brief = [
        {
            "key": "project_overview",
            "label": "Project Type & Objective",
            "value": _join_or_tbc(project_types + confirmed_goals),
            "status": "Confirmed" if (project_types or confirmed_goals) else "Missing",
        },
        {
            "key": "deliverables_scope",
            "label": "Confirmed Pages / Deliverables",
            "value": _join_or_tbc(page_summary_parts),
            "status": "Confirmed" if page_summary_parts else "Missing",
        },
        {
            "key": "core_features",
            "label": "Confirmed Features & Functionality",
            "value": _join_or_tbc(confirmed_features),
            "status": "Confirmed" if confirmed_features else "Missing",
        },
        {
            "key": "timeline",
            "label": "Timeline & Deadlines",
            "value": _join_or_tbc(confirmed_dates),
            "status": "Confirmed" if confirmed_dates else "Missing",
        },
        {
            "key": "budget",
            "label": "Budget & Commercial Terms",
            "value": _join_or_tbc(confirmed_budgets),
            "status": "Confirmed" if confirmed_budgets else "Missing",
        },
        {
            "key": "tech_constraints",
            "label": "Tech Stack, Platform & Hosting",
            "value": _join_or_tbc(confirmed_tech + confirmed_hosting),
            "status": "Confirmed" if (confirmed_tech or confirmed_hosting) else "Missing",
        },
        {
            "key": "responsibilities",
            "label": "Client Responsibilities & Content",
            "value": _join_or_tbc(confirmed_responsibilities),
            "status": "Confirmed" if confirmed_responsibilities else "Missing",
        },
        {
            "key": "revisions",
            "label": "Revisions & Maintenance",
            "value": _join_or_tbc(confirmed_revisions),
            "status": "Confirmed" if confirmed_revisions else "Missing",
        },
        {
            "key": "definition_of_done",
            "label": "Definition of Done / Sign-Off Criteria",
            "value": _join_or_tbc(confirmed_dod),
            "status": "Confirmed" if confirmed_dod else "Missing",
        },
    ]

    # 6. BUILD DELIVERABLES CHECKLIST
    checklist: List[Dict[str, Any]] = []
    chk_idx = 1

    def add_chk(text_label: str, category: str, status: str, quote: Optional[str] = None) -> None:
        nonlocal chk_idx
        checklist.append({
            "id": f"CHK-{chk_idx:02d}",
            "text": text_label,
            "category": category,
            "status": status,
            "checked": False,
            "quote": quote,
        })
        chk_idx += 1

    for page in dict.fromkeys(confirmed_pages_list):
        add_chk(f"Design & build {page}", "Deliverable", "Confirmed", page)

    for c in confirmed:
        if c["category"] == "Features":
            add_chk(f"Implement {c['title']} ({c['quote']})", "Feature", "Confirmed", c["quote"])

    if confirmed_tech:
        add_chk(
            f"Configure technical stack: {', '.join(dict.fromkeys(confirmed_tech))}",
            "Technical",
            "Confirmed",
            confirmed_tech[0],
        )

    if not confirmed_pages_list:
        add_chk("Finalize exact page/screen sitemap — To be confirmed", "Scope Gate", TO_BE_CONFIRMED)
    if not confirmed_features:
        add_chk("Confirm required interactive features — To be confirmed", "Scope Gate", TO_BE_CONFIRMED)
    if not confirmed_responsibilities:
        add_chk("Receive client copy, images & brand assets — To be confirmed", "Content Gate", TO_BE_CONFIRMED)
    if not confirmed_dates:
        add_chk("Lock delivery milestones & launch date — To be confirmed", "Timeline Gate", TO_BE_CONFIRMED)
    if not confirmed_dod:
        add_chk("Agree on Definition of Done & QA sign-off criteria — To be confirmed", "Sign-Off Gate", TO_BE_CONFIRMED)

    # 7. PRIORITISED CLIENT QUESTIONS
    priority_rank = {"High": 0, "Medium": 1, "Low": 2}
    combined_q = missing_questions_pool + vague_questions_pool
    combined_q.sort(key=lambda x: (priority_rank.get(x["priority"], 2), x["category"]))

    client_questions: List[Dict[str, Any]] = []
    seen_q_topics = set()
    q_idx = 1
    for q in combined_q:
        topic_key = q["question"].strip().lower()
        if topic_key in seen_q_topics:
            continue
        seen_q_topics.add(topic_key)
        client_questions.append({
            "id": f"Q-{q_idx:02d}",
            "priority": q["priority"],
            "category": q["category"],
            "question": q["question"],
            "reason": q["reason"],
            "linked_id": q["linked_id"],
            "source_quote": q.get("source_quote"),
            "selected": q["priority"] in ("High", "Medium") or q_idx <= 6,
        })
        q_idx += 1
        if len(client_questions) >= 10:
            break

    # 8. READINESS SCORE & INLINE HIGHLIGHT SPANS
    confirmed_dimensions = sum(1 for field in editable_brief if field["status"] == "Confirmed")
    total_dimensions = len(editable_brief)
    base_score = (confirmed_dimensions / total_dimensions) * 100.0
    vague_penalty = min(25.0, len(unclear) * 4.0)
    readiness_score = int(round(max(5.0, min(100.0, base_score - vague_penalty))))
    if confirmed_dimensions == 0 and len(unclear) > 0:
        readiness_score = max(5, min(15, readiness_score))

    if readiness_score >= 80 and len(unclear) <= 2:
        ambiguity_risk = "Low"
    elif readiness_score >= 55:
        ambiguity_risk = "Moderate"
    elif readiness_score >= 30:
        ambiguity_risk = "High"
    else:
        ambiguity_risk = "Critical"

    raw_spans: List[Dict[str, Any]] = []
    for item in unclear:
        raw_spans.append({
            "id": item["id"],
            "status": "Unclear",
            "start": item["start"],
            "end": item["end"],
            "quote": item["quote"],
            "label": item["title"],
            "category": item["category"],
            "priority": 1,
        })
    for item in confirmed:
        raw_spans.append({
            "id": item["id"],
            "status": "Confirmed",
            "start": item["start"],
            "end": item["end"],
            "quote": item["quote"],
            "label": item["title"],
            "category": item["category"],
            "priority": 2,
        })

    raw_spans.sort(key=lambda s: (s["start"], s["priority"], s["end"] - s["start"]))
    highlights: List[Dict[str, Any]] = []
    last_end = -1
    for sp in raw_spans:
        if sp["start"] >= last_end and sp["end"] > sp["start"]:
            highlights.append({
                "id": sp["id"],
                "status": sp["status"],
                "start": sp["start"],
                "end": sp["end"],
                "quote": sp["quote"],
                "label": sp["label"],
                "category": sp["category"],
            })
            last_end = sp["end"]

    total_cited = len(confirmed) + len(unclear)
    verified_cited = sum(1 for x in (confirmed + unclear) if x.get("verified"))

    return {
        "original_request": text,
        "metrics": {
            "readiness_score": readiness_score,
            "ambiguity_risk": ambiguity_risk,
            "confirmed_count": len(confirmed),
            "unclear_count": len(unclear),
            "missing_count": len(missing),
            "confirmed_dimensions": confirmed_dimensions,
            "total_dimensions": total_dimensions,
            "word_count": len(text.split()),
            "char_count": len(text),
        },
        "grounding_audit": {
            "mode": "deterministic+ai-verified" if ai_accepted_count > 0 else "deterministic-grounded",
            "total_cited_items": total_cited,
            "verified_verbatim_quotes": verified_cited,
            "rejected_ungrounded_ai_claims": ai_rejected_count,
            "hallucination_guard": "ACTIVE — 100% of cited quotes verified as verbatim substrings",
        },
        "confirmed": confirmed,
        "unclear": unclear,
        "missing": missing,
        "editable_brief": editable_brief,
        "deliverables_checklist": checklist,
        "client_questions": client_questions,
        "highlights": highlights,
    }


def compare_with_followup(original_request: str, client_reply: str) -> Dict[str, Any]:
    """Compare initial request against (initial request + client follow-up reply)."""
    before = analyze_request(original_request)
    combined_text = (
        f"{original_request.strip()}\n\n--- Client Follow-Up Reply ---\n{client_reply.strip()}"
    )
    after = analyze_request(combined_text)

    before_missing_titles = {m["title"] for m in before["missing"]}
    after_missing_titles = {m["title"] for m in after["missing"]}
    resolved_gaps = sorted(before_missing_titles - after_missing_titles)
    still_missing = sorted(after_missing_titles)

    before_confirmed_quotes = {c["quote"].lower() for c in before["confirmed"]}
    newly_confirmed = [
        c for c in after["confirmed"] if c["quote"].lower() not in before_confirmed_quotes
    ]

    score_before = before["metrics"]["readiness_score"]
    score_after = after["metrics"]["readiness_score"]

    return {
        "before_score": score_before,
        "after_score": score_after,
        "score_delta": score_after - score_before,
        "resolved_gaps": resolved_gaps,
        "still_missing": still_missing,
        "newly_confirmed": newly_confirmed,
        "updated_review": after,
    }


def render_markdown_export(
    review_payload: Dict[str, Any], project_title: str = "Project Brief Draft"
) -> str:
    """Render a clean, client-ready Markdown document from the edited or raw review."""
    brief_fields = review_payload.get("editable_brief", [])
    checklist = review_payload.get("deliverables_checklist", [])
    questions = review_payload.get("client_questions", [])
    metrics = review_payload.get("metrics", {})
    original = review_payload.get("original_request", "")

    lines: List[str] = [
        f"# {project_title}",
        "",
        f"> Generated with **BriefReady** (Readiness Score: {metrics.get('readiness_score', 'N/A')}% | Ambiguity Risk: {metrics.get('ambiguity_risk', 'N/A')})",
        "> Unresolved fields are explicitly marked **To be confirmed** — no assumptions invented.",
        "",
        "## 1. Project Brief Summary",
        "",
        "| Brief Section | Confirmed Detail / Status | Status |",
        "|---|---|---|",
    ]

    for field in brief_fields:
        lbl = str(field.get("label", "")).replace("|", "\\|")
        val = str(field.get("value", TO_BE_CONFIRMED)).replace("|", "\\|").replace("\n", " ")
        st = str(field.get("status", "Missing"))
        lines.append(f"| **{lbl}** | {val} | {st} |")

    lines.extend(["", "## 2. Deliverables & Scope Checklist", ""])
    for item in checklist:
        box = "x" if item.get("checked") else " "
        st = item.get("status", TO_BE_CONFIRMED)
        lines.append(f"- [{box}] {item.get('text', '')} *({st})*")

    selected_qs = [q for q in questions if q.get("selected", True)]
    if selected_qs:
        lines.extend(["", "## 3. Prioritised Questions for Client", ""])
        for idx, q in enumerate(selected_qs, 1):
            lines.append(f"{idx}. **[{q.get('priority', 'Medium')}]** {q.get('question', '')}")

    if original:
        lines.extend([
            "",
            "## 4. Original Client Request (Verbatim Reference)",
            "",
            "```text",
            original,
            "```",
        ])

    return "\n".join(lines) + "\n"
