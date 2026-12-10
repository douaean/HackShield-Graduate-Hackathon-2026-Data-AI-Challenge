import json
import re
import unittest
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

from vericlaim.decision_contract import DecisionValidationError
from vericlaim.risk_assessment import RiskAssessmentError, assess_risk


class RiskAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.form = {"policy_id": "POL-TEST", "incident": {"date": "2024-02-29"}, "estimated_amount_eur": 2500}
        self.estimate = {"estimate_date": "2024-03-01", "amount_eur": 2500}
        self.policy = {"policy_id": "POL-TEST"}
        self.store = {
            "claim_id": "TEST-RISK",
            "domain": "auto",
            "evidences": [
                {"evidence_id": evidence_id, "source_type": source_type,
                 "claim": "Synthetic test evidence", "confidence": 1, "attributes": attributes}
                for evidence_id, source_type, attributes in (
                    ("ev-form-incident", "form", self.form),
                    ("ev-pdf-estimate", "pdf", self.estimate),
                    ("ev-contract-policy", "contract", self.policy),
                )
            ],
            "fraud": {"score": 0, "signals": []},
            "consistency": {"status": "ambiguous", "issues": ["analysis_pending"]},
        }

    def assert_assessment(self, score, status):
        result = assess_risk(self.store)
        self.assertEqual(result["fraud"]["score"], score)
        self.assertEqual(result["consistency"]["status"], status)
        return result

    def test_consistent_inputs_and_same_day_estimate(self):
        self.estimate["estimate_date"] = "2024-02-29"
        result = self.assert_assessment(0, "consistent")
        self.assertEqual(result["consistency"]["issues"], [])

    def test_earlier_estimate(self):
        self.estimate["estimate_date"] = "2024-02-28"
        result = self.assert_assessment(0.5, "inconsistent")
        self.assertIn("1 jour(s)", result["fraud"]["signals"][0])

    def test_material_amount_mismatch(self):
        self.form["estimated_amount_eur"] = 1800
        result = self.assert_assessment(0.3, "inconsistent")
        self.assertIn("Écart 700 EUR", result["fraud"]["signals"][0])

    def test_both_contradictions_with_schema_and_existing_citations(self):
        self.estimate["estimate_date"] = "2024-02-28"
        self.form["estimated_amount_eur"] = 3200
        result = self.assert_assessment(0.8, "inconsistent")
        signals = result["fraud"]["signals"]
        self.assertEqual([s.split()[0] for s in signals], ["ESTIMATE_BEFORE_INCIDENT", "MATERIAL_AMOUNT_MISMATCH"])
        self.assertEqual(result["consistency"]["issues"], signals)
        existing_ids = {evidence["evidence_id"] for evidence in result["evidences"]}
        for signal in signals:
            cited_ids = set(re.findall(r"ev-[a-z0-9-]+", signal))
            self.assertEqual(cited_ids, {"ev-form-incident", "ev-pdf-estimate"})
            self.assertTrue(cited_ids <= existing_ids)
        schema = Path(__file__).resolve().parents[1] / "contracts" / "evidence-store.schema.json"
        Draft202012Validator(json.loads(schema.read_text(encoding="utf-8"))).validate(result)

    def test_strict_amount_thresholds(self):
        for estimate, declared, score in (
            (2000, 2500, 0),
            (3000, 3600, 0),
            (3000, 3501, 0),
            (3000, 3600.01, 0.3),
        ):
            with self.subTest(estimate=estimate, declared=declared):
                self.estimate["amount_eur"] = estimate
                self.form["estimated_amount_eur"] = declared
                self.assert_assessment(score, "inconsistent" if score else "consistent")

    def test_missing_estimate_has_no_dangling_citation(self):
        del self.store["evidences"][1]
        result = self.assert_assessment(0, "ambiguous")
        self.assertIn("RISK_EVIDENCE_MISSING", result["consistency"]["issues"][0])
        self.assertNotIn("ev-pdf-estimate", " ".join(result["consistency"]["issues"]))

    def test_wrong_evidence_source_type(self):
        self.store["evidences"][1]["source_type"] = "form"
        self.estimate["estimate_date"] = "2024-02-28"
        result = self.assert_assessment(0, "ambiguous")
        self.assertIn("RISK_SOURCE_TYPE_INVALID", result["consistency"]["issues"][0])

    def test_invalid_date(self):
        for value in ("2023-02-29", "2024-3-1", "2024-03-01T00:00:00", None):
            with self.subTest(value=value):
                self.estimate["estimate_date"] = value
                result = self.assert_assessment(0, "ambiguous")
                self.assertIn("attributes.estimate_date", result["consistency"]["issues"][0])

    def test_invalid_amount(self):
        for value in (-1, True, float("nan"), float("inf"), "2500"):
            with self.subTest(value=value):
                self.estimate["amount_eur"] = value
                result = self.assert_assessment(0, "ambiguous")
                self.assertIn("attributes.amount_eur", result["consistency"]["issues"][0])

    def test_zero_estimate(self):
        self.estimate["amount_eur"] = 0
        result = self.assert_assessment(0, "ambiguous")
        self.assertIn("RISK_ZERO_ESTIMATE", result["consistency"]["issues"][0])

    def test_policy_mismatch(self):
        self.policy["policy_id"] = "OTHER-POL"
        result = self.assert_assessment(0, "ambiguous")
        self.assertIn("RISK_POLICY_ID_MISMATCH", result["consistency"]["issues"][0])

    def test_does_not_mutate_or_share_nested_objects(self):
        before = deepcopy(self.store)
        result = assess_risk(self.store)
        self.assertEqual(self.store, before)
        result["evidences"][0]["attributes"]["incident"]["date"] = "2025-01-01"
        self.assertEqual(self.store, before)

    def test_idempotence_and_preservation_of_other_issues(self):
        self.store["consistency"]["issues"].append("EXTERNAL_CHECK")
        self.estimate["estimate_date"] = "2024-02-28"
        self.policy["policy_id"] = "OTHER-POL"
        result = self.assert_assessment(0.5, "inconsistent")
        self.assertEqual(result, assess_risk(result))
        self.assertIn("EXTERNAL_CHECK", result["consistency"]["issues"])
        self.assertNotIn("analysis_pending", result["consistency"]["issues"])

    def test_stale_owned_findings_are_replaced(self):
        self.estimate["estimate_date"] = "2024-02-28"
        result = assess_risk(self.store)
        result["evidences"][1]["attributes"]["estimate_date"] = "2024-03-01"
        refreshed = assess_risk(result)
        self.assertEqual(refreshed["fraud"], {"score": 0, "signals": []})
        self.assertEqual(refreshed["consistency"]["issues"], [])

    def test_conflicting_fraud_results_are_rejected(self):
        for fraud in ({"score": 0.3, "signals": []}, {"score": 0, "signals": ["EXTERNAL_SIGNAL"]}):
            with self.subTest(fraud=fraud):
                self.store["fraud"] = fraud
                with self.assertRaises(RiskAssessmentError) as error:
                    assess_risk(self.store)
                self.assertEqual(error.exception.code, "fraud_conflict")
                self.assertEqual(self.store["fraud"], fraud)

    def test_invalid_schema(self):
        del self.store["fraud"]
        with self.assertRaises(DecisionValidationError) as error:
            assess_risk(self.store)
        self.assertEqual(error.exception.code, "evidence_store_invalid")

    def test_duplicate_ids_are_rejected(self):
        self.store["evidences"].append(self.store["evidences"][0])
        with self.assertRaises(RiskAssessmentError) as error:
            assess_risk(self.store)
        self.assertEqual(error.exception.code, "duplicate_evidence_id")
