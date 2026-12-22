"""Unit tests for the BriefReady Grounded Extraction Engine."""

import unittest

from backend.engine.extractor import (
    TO_BE_CONFIRMED,
    analyze_request,
    compare_with_followup,
    render_markdown_export,
    verify_grounding,
)
from backend.engine.samples import SAMPLES


class TestGroundedEngine(unittest.TestCase):
    def test_vague_classic_request_flags_vague_terms_and_never_invents_facts(self):
        text = SAMPLES[0]["text"]
        res = analyze_request(text)

        # Must flag key vague words
        unclear_quotes = {u["quote"].lower() for u in res["unclear"]}
        for expected in ("modern", "quickly", "clean", "simple", "user-friendly", "standard features", "good seo", "affordable", "asap"):
            self.assertIn(expected, unclear_quotes, f"Expected vague term '{expected}' to be flagged")

        # Must mark unresolved brief sections explicitly as "To be confirmed"
        fields_by_key = {f["key"]: f for f in res["editable_brief"]}
        self.assertEqual(fields_by_key["deliverables_scope"]["value"], TO_BE_CONFIRMED)
        self.assertEqual(fields_by_key["timeline"]["value"], TO_BE_CONFIRMED)
        self.assertEqual(fields_by_key["budget"]["value"], TO_BE_CONFIRMED)
        self.assertEqual(fields_by_key["definition_of_done"]["value"], TO_BE_CONFIRMED)

        # Readiness score should reflect high risk
        self.assertLess(res["metrics"]["readiness_score"], 35)
        self.assertIn(res["metrics"]["ambiguity_risk"], ("Critical", "High"))

        # Must generate actionable client questions
        self.assertGreaterEqual(len(res["client_questions"]), 5)

    def test_all_samples_pass_strict_verbatim_grounding(self):
        for sample in SAMPLES:
            text = sample["text"]
            res = analyze_request(text)
            for item in res["confirmed"] + res["unclear"]:
                self.assertTrue(item["verified"])
                q = item["quote"]
                s = item["start"]
                e = item["end"]
                self.assertEqual(
                    text[s:e],
                    q,
                    f"Span mismatch in {sample['id']}: text[{s}:{e}]={text[s:e]!r} != {q!r}",
                )

            # Highlight spans must be non-overlapping and sorted
            last_end = -1
            for hl in res["highlights"]:
                self.assertGreaterEqual(hl["start"], last_end)
                self.assertGreater(hl["end"], hl["start"])
                self.assertEqual(text[hl["start"]:hl["end"]], hl["quote"])
                last_end = hl["end"]

    def test_detailed_rfp_achieves_high_readiness(self):
        text = SAMPLES[3]["text"]
        res = analyze_request(text)
        self.assertGreaterEqual(res["metrics"]["readiness_score"], 85)
        self.assertEqual(res["metrics"]["ambiguity_risk"], "Low")
        self.assertEqual(res["metrics"]["missing_count"], 0)

    def test_hallucination_guard_rejects_ungrounded_ai_claims(self):
        text = "Build a modern website quickly for our bakery."
        fake_ai = [
            {
                "status": "Confirmed",
                "category": "Budget",
                "title": "Hallucinated budget",
                "detail": "Invented $10,000 budget",
                "quote": "$10,000",
            },
            {
                "status": "Confirmed",
                "category": "Deliverables",
                "title": "Valid bakery reference",
                "detail": "Client mentioned bakery",
                "quote": "our bakery",
            },
        ]
        res = analyze_request(text, ai_suggestions=fake_ai)
        self.assertEqual(res["grounding_audit"]["rejected_ungrounded_ai_claims"], 1)
        quotes = [c["quote"] for c in res["confirmed"]]
        self.assertNotIn("$10,000", quotes)
        self.assertIn("our bakery", quotes)

    def test_verify_grounding_edge_cases(self):
        self.assertIsNone(verify_grounding("Hello world", "not present"))
        self.assertIsNone(verify_grounding("", "abc"))
        self.assertEqual(verify_grounding("Build React App", "react"), ("React", 6, 11))

    def test_client_reply_diff_improves_readiness_and_resolves_gaps(self):
        initial = SAMPLES[0]["text"]
        reply = (
            "We need 5 pages: Home, Menu, About, Catering, Contact. "
            "Features: contact form and Google Analytics. "
            "Our team will provide all photos and copy by May 2. "
            "Launch date is May 22. Budget is $2,200 fixed with 2 rounds of revisions included. "
            "Hosted on Vercel (we own the domain). "
            "Definition of done: all 5 pages pass mobile QA."
        )
        diff = compare_with_followup(initial, reply)
        self.assertGreater(diff["after_score"], diff["before_score"])
        self.assertGreater(diff["score_delta"], 35)
        self.assertGreaterEqual(len(diff["resolved_gaps"]), 6)
        self.assertGreater(len(diff["newly_confirmed"]), 4)

    def test_markdown_export_contains_all_sections(self):
        res = analyze_request(SAMPLES[1]["text"])
        md = render_markdown_export(res, project_title="SaaS Waitlist Brief")
        self.assertIn("# SaaS Waitlist Brief", md)
        self.assertIn("## 1. Project Brief Summary", md)
        self.assertIn("## 2. Deliverables & Scope Checklist", md)
        self.assertIn("## 3. Prioritised Questions for Client", md)
        self.assertIn("## 4. Original Client Request", md)
        self.assertIn("To be confirmed", md)


if __name__ == "__main__":
    unittest.main()
