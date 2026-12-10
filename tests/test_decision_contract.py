import unittest

from vericlaim.decision_contract import DecisionValidationError, validate_decision


class DecisionContractTests(unittest.TestCase):
    def setUp(self):
        self.store = {
            "claim_id": "CLM-TEST",
            "domain": "auto",
            "evidences": [
                {"evidence_id": "ev-form", "source_type": "form", "claim": "Collision déclarée.", "confidence": 1},
                {"evidence_id": "ev-estimate", "source_type": "pdf", "claim": "Devis de 500 €.", "confidence": 1},
                {"evidence_id": "ev-clause", "source_type": "contract", "claim": "Franchise de 100 €.",
                 "confidence": 1, "attributes": {"clause_id": "C-05"}},
            ],
            "fraud": {"score": 0.1, "signals": []},
            "consistency": {"status": "consistent", "issues": []},
        }
        self.decision = {
            "claim_id": "CLM-TEST",
            "decision": "covered",
            "route": "automatic",
            "fraud_score": 0.1,
            "fraud_signals": [],
            "eligible_amount_eur": 400,
            "citations": ["ev-form", "ev-estimate", "ev-clause"],
            "confidence": 0.9,
            "needs_human_review": False,
            "explanation": "Le montant admissible est de 400 €.",
            "reasons": [{"code": "deductible", "text": "Le devis est réduit de la franchise.",
                         "evidence_ids": ["ev-estimate", "ev-clause", "ev-form"], "clause_ids": ["C-05"]}],
            "errors": [],
        }

    def assert_validation_error(self, code):
        with self.assertRaises(DecisionValidationError) as caught:
            validate_decision(self.decision, self.store)
        self.assertEqual(caught.exception.code, code)
        self.assertTrue(caught.exception.message)

    def test_valid_decision(self):
        self.assertIs(validate_decision(self.decision, self.store), self.decision)

    def test_missing_citation(self):
        self.decision["citations"].append("ev-absent")
        self.assert_validation_error("citation_invalid")

    def test_clause_mismatch(self):
        self.decision["reasons"][0]["clause_ids"] = ["C-02"]
        self.assert_validation_error("citation_invalid")

    def test_duplicate_evidence_ids(self):
        self.store["evidences"].append(self.store["evidences"][0].copy())
        self.assert_validation_error("duplicate_evidence_id")

    def test_inconsistent_routing(self):
        self.decision["route"] = "fraud_review"
        self.assert_validation_error("routing_invalid")

    def test_score_outside_bounds(self):
        for value in (-0.1, 1.1, True, float("nan")):
            with self.subTest(value=value):
                self.decision["fraud_score"] = value
                self.assert_validation_error("decision_invalid")

    def test_claim_id_mismatch(self):
        self.decision["claim_id"] = "OTHER-CLAIM"
        self.assert_validation_error("claim_id_mismatch")

    def test_invalid_evidence_store(self):
        self.store["evidences"][0]["source_type"] = "unknown"
        self.assert_validation_error("evidence_store_invalid")

    def test_fraud_mismatch(self):
        self.decision["fraud_signals"] = ["Un signal ajouté à la décision."]
        self.assert_validation_error("fraud_mismatch")

    def test_missing_error_reference(self):
        self.decision["errors"] = [{"code": "missing", "message": "Preuve manquante.", "evidence_ids": ["ev-absent"]}]
        self.assert_validation_error("citation_invalid")

    def test_citations_must_match_reasons(self):
        self.decision["citations"].remove("ev-form")
        self.assert_validation_error("citation_invalid")

    def test_reason_requires_evidence(self):
        self.decision["reasons"][0]["evidence_ids"] = []
        self.assert_validation_error("citation_invalid")
