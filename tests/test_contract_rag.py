import json
import unittest

from vericlaim.contract_rag import _evidence_checks, _fallback_explanation, _validate_assessments
from vericlaim.contract_retrieval import Clause


class ContractRAGTests(unittest.TestCase):
    def setUp(self):
        self.store = {
            "evidences": [
                {
                    "evidence_id": "ev-form-incident",
                    "source_type": "form",
                    "attributes": {
                        "incident": {"date": "2026-11-17", "description": "Parking impact."}
                    },
                },
                {
                    "evidence_id": "ev-contract-policy",
                    "source_type": "contract",
                    "attributes": {
                        "effective_from": "2026-01-01",
                        "effective_to": "2026-12-31",
                        "deductible_eur": 300,
                    },
                },
                {
                    "evidence_id": "ev-form-estimate-check",
                    "source_type": "form",
                    "attributes": {"check_type": "manifest_completeness", "exists": False},
                },
            ],
            "consistency": {
                "damage_check": {
                    "status": "compatible",
                    "unchecked_dimensions": [],
                    "evidence_ids": ["ev-form-incident"],
                }
            },
        }

    def test_python_checks_calculate_period_and_report_missing_estimate(self):
        checks = _evidence_checks(self.store)
        self.assertEqual(checks["policy_period"]["status"], "within")
        self.assertEqual(checks["repair_amount_after_deductible"]["status"], "unavailable")
        self.assertEqual(checks["document_availability"]["repair_estimate"], "missing")

    def test_c03_fallback_does_not_claim_missing_estimate_is_present(self):
        explanation = _fallback_explanation("C-03", _evidence_checks(self.store))
        self.assertIn("repair estimate is missing", explanation)
        self.assertNotIn("repair estimate is present", explanation)
        self.assertIn("does not assess whether damage evidence is reasonable", explanation)

    def test_c03_fallback_reports_present_estimate_but_not_its_reasonableness(self):
        self.store["evidences"].append({
            "evidence_id": "ev-pdf-estimate",
            "source_type": "pdf",
            "attributes": {"amount_eur": 1850},
        })
        explanation = _fallback_explanation("C-03", _evidence_checks(self.store))
        self.assertIn("repair estimate is present", explanation)
        self.assertIn("does not assess whether damage evidence is reasonable", explanation)

    def test_c04_fallback_mentions_known_risk_signals_and_does_not_call_them_proof(self):
        self.store["fraud"] = {
            "signals": [
                "MATERIAL_AMOUNT_MISMATCH [ev-form-incident, ev-pdf-estimate]"
            ]
        }
        self.store["evidences"].append({
            "evidence_id": "ev-pdf-estimate",
            "source_type": "pdf",
            "attributes": {"amount_eur": 1850},
        })
        checks = _evidence_checks(self.store)
        explanation = _fallback_explanation("C-04", checks)
        self.assertIn("MATERIAL_AMOUNT_MISMATCH", explanation)
        self.assertIn("history evidence was not supplied", explanation.casefold())
        self.assertIn("do not prove fraud", explanation)
        self.assertEqual(
            checks["recorded_risk_signals"]["evidence_ids"],
            ["ev-form-incident", "ev-pdf-estimate"],
        )

    def test_unretrieved_clause_is_logged_and_missing_retrieved_clause_is_unclear(self):
        clauses = (
            Clause("C-01", "Collision damage", "Exact policy text.", "contract.md#C-01"),
            Clause("C-03", "Evidence requirement", "Evidence clause text.", "contract.md#C-03"),
        )
        response = json.dumps({"assessments": [
            {
                "clause_id": "C-01",
                "assessment": "supports",
                "explanation": "Incident date is within the policy period.",
                "evidence_ids": ["ev-form-incident", "ev-contract-policy"],
            },
            {
                "clause_id": "C-99",
                "assessment": "supports",
                "explanation": "Unretrieved clause.",
                "evidence_ids": ["ev-form-incident"],
            },
        ]})
        valid_ids = {item["evidence_id"] for item in self.store["evidences"]}
        assessments, events = _validate_assessments(
            response, clauses, valid_ids, _evidence_checks(self.store)
        )
        self.assertEqual([item["clause_id"] for item in assessments], ["C-01", "C-03"])
        self.assertEqual(assessments[0]["origin"], "llm")
        self.assertEqual(assessments[1]["assessment"], "unclear")
        self.assertEqual(assessments[1]["origin"], "python_guardrail")
        self.assertEqual(
            {event["code"] for event in events},
            {"unretrieved_clause_reference", "missing_clause_assessment"},
        )


if __name__ == "__main__":
    unittest.main()
