"""Curated dictionary of vague, subjective, or open-ended project request phrases."""

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class VagueTermRule:
    pattern: str          # Regex pattern (case-insensitive word-boundary matched)
    display_term: str     # Human-readable canonical term
    category: str         # Design, Timeline, Scope, Quality, Budget, Functionality
    severity: str         # High, Medium, Low
    why_unclear: str      # Plain-English explanation of why this creates scope risk
    suggested_question: str


VAGUE_TERM_RULES: Tuple[VagueTermRule, ...] = (
    # --- Timeline & Speed ---
    VagueTermRule(
        r"\b(?:quickly|quick|fast|asap|a\.s\.a\.p\.|urgent|urgently|right away|immediately|super fast)\b",
        "Vague urgency / timeline",
        "Timeline",
        "High",
        "Urgency words do not specify a calendar deadline, milestone schedule, or launch date.",
        "What is the exact target launch date or hard deadline (and are there intermediate review milestones)?",
    ),
    VagueTermRule(
        r"\b(?:soon|shortly|in a bit|sometime soon|next couple of|a few days|a few weeks|as soon as possible)\b",
        "Approximate timeframe",
        "Timeline",
        "High",
        "An approximate timeframe leaves room for mismatched expectations on delivery date.",
        "Can you confirm a specific target delivery date (DD/MM/YYYY) so we can plan milestones?",
    ),
    # --- Design & Aesthetics ---
    VagueTermRule(
        r"\b(?:modern|sleek|clean|fresh|stylish|trendy|cool|awesome|nice|pretty|beautiful|stunning|premium|professional|aesthetic|minimal|minimalist)\b",
        "Subjective design adjective",
        "Design",
        "Medium",
        "Visual style terms are subjective and can mean completely different layouts, colors, and typography.",
        "Could you share 2–3 reference websites or brand guidelines that capture the visual style you have in mind?",
    ),
    VagueTermRule(
        r"\b(?:redesign|refresh|revamp|overhaul|upgrade|makeover)\b",
        "Undefined redesign scope",
        "Design",
        "High",
        "A redesign could mean minor visual styling tweaks or a full architecture, copy, and layout rebuild.",
        "Should this redesign keep your existing site structure and copy, or are we restructuring pages and content from scratch?",
    ),
    # --- Scope & Quantity ---
    VagueTermRule(
        r"\b(?:a few pages|some pages|several pages|multiple pages|standard pages|usual pages|basic pages|few screens|some screens)\b",
        "Unspecified page/screen count",
        "Scope",
        "High",
        "Saying 'a few' or 'standard' pages does not establish the exact number or names of pages to build.",
        "Which exact pages or screens must be included in v1 (e.g., Home, About, Services, Pricing, Contact)?",
    ),
    VagueTermRule(
        r"\b(?:etc\.?|and more|and stuff|and things|similar features|standard features|usual features|everything needed|all the basics|basic features)\b",
        "Open-ended feature phrase",
        "Scope",
        "High",
        "Open-ended phrases ('etc.', 'standard features') invite major scope creep after work starts.",
        "Could you list the exact must-have features for launch so nothing assumed is left out or added unexpectedly?",
    ),
    VagueTermRule(
        r"\b(?:simple|basic|lightweight|small|straightforward|easy)\b",
        "Subjective complexity term",
        "Scope",
        "Medium",
        "What feels 'simple' to a client can still involve hidden backend logic, edge cases, or integrations.",
        "When you say 'simple/basic', which specific capabilities are required for v1 and which can wait for later?",
    ),
    # --- Usability & Quality ---
    VagueTermRule(
        r"\b(?:user[- ]friendly|intuitive|easy to use|smooth|seamless|engaging|interactive|responsive)\b",
        "Unmeasured UX expectation",
        "Quality",
        "Medium",
        "UX terms need concrete criteria (target devices, key user flows, animations, or accessibility targets).",
        "Which devices/browsers are top priority (mobile-first vs desktop), and are there specific interactive flows or accessibility standards required?",
    ),
    VagueTermRule(
        r"\b(?:good seo|seo[- ]friendly|high converting|fast loading|high performance|scalable|secure|robust)\b",
        "Unquantified technical/quality goal",
        "Quality",
        "Medium",
        "Non-functional goals need measurable acceptance criteria (e.g., on-page meta tags vs full SEO audit, expected traffic load).",
        "What measurable criteria will define success here (e.g., basic meta tags and sitemap, Lighthouse score target, or expected user volume)?",
    ),
    # --- Budget & Commercial ---
    VagueTermRule(
        r"\b(?:affordable|cheap|reasonable|budget[- ]friendly|low cost|not too expensive|fair price|tight budget|flexible budget)\b",
        "Unspecified budget range",
        "Budget",
        "High",
        "Relative price adjectives do not establish a concrete budget range or payment structure.",
        "What budget range have you allocated for this project so we can tailor scope and priorities accordingly?",
    ),
    # --- Content & Assets ---
    VagueTermRule(
        r"\b(?:some content|some photos|we have stuff|will send later|placeholder|dummy text)\b",
        "Unconfirmed content readiness",
        "Responsibilities",
        "Medium",
        "Unclear content readiness frequently stalls launches when copy, images, or logos arrive late.",
        "Who will supply the final text copy, images, and brand assets, and when will they be ready?",
    ),
    # --- Integrations & Tech ---
    VagueTermRule(
        r"\b(?:integrate with our tools|connect everything|automate|ai[- ]powered|smart|dashboard|portal|crm)\b",
        "Broad technical capability",
        "Functionality",
        "High",
        "Broad capability words hide major technical decisions (specific platforms, user roles, data schemas, and API limits).",
        "Which exact third-party tools, user roles, or workflows need to be connected in this first release?",
    ),
)
