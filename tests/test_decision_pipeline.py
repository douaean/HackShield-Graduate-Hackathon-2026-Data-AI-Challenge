import json
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from vericlaim.contract_retrieval import clause_to_evidence, load_clauses
from vericlaim.decision_contract import validate_decision
from vericlaim.decision_pipeline import DecisionPipelineError, analyze_evidence


def _evidence(evidence_id, source_type, **attributes):
    return {
        "evidence_id": evidence_id, "source_type": source_type,
        "claim": "Synthetic extracted evidence.", "confidence": 1.0, "attributes": attributes,
    }


class DecisionPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clauses = load_clauses()

    def setUp(self):
        self.form = _evidence("ev-form-incident", "form", policy_id="TEST-POLICY", estimated_amount_eur=1000,
                              incident={"date": "2025-02-01", "type": "collision", "description": "Choc latéral."})
        self.estimate = _evidence("ev-pdf-estimate", "pdf", estimate_date="2025-02-02",
                                  amount_eur=1000, damage_areas=["left_front_door"])
        self.policy = _evidence("ev-contract-policy", "contract", policy_id="TEST-POLICY", coverage=["collision_damage"],
                                effective_from="2025-01-01", effective_to="2025-12-31", deductible_eur=100)
        self.store = {
            "claim_id": "TEST-HANDOFF", "domain": "auto", "evidences": [self.form, self.estimate, self.policy],
            "fraud": {"score": 0, "signals": []},
            "consistency": {"status": "ambiguous", "issues": ["analysis_pending"]},
        }

    def analyze(self, clauses=None):
        result = analyze_evidence(self.store, self.clauses if clauses is None else clauses)
        decision = result["decision"]
        self.assertIs(validate_decision(decision, result["evidence_store"]), decision)
        return result

    def assert_pipeline_error(self, stage, code):
        with self.assertRaises(DecisionPipelineError) as error:
            self.analyze()
        self.assertEqual((error.exception.stage, error.exception.code), (stage, code))
        self.assertTrue(error.exception.message)

    def test_collision_and_existing_identical_evidence(self):
        self.store["evidences"].append(clause_to_evidence(self.clauses[0]))
        result = self.analyze()
        decision = result["decision"]
        self.assertEqual((decision["decision"], decision["route"], decision["eligible_amount_eur"]), ("covered", "automatic", 900))
        enriched = result["evidence_store"]
        self.assertEqual(enriched["consistency"]["damage_check"]["status"], "compatible")
        self.assertNotIn("analysis_pending", enriched["consistency"]["issues"])
        ids = [item["evidence_id"] for item in enriched["evidences"]]
        self.assertEqual(ids.count("ev-contract-c-01"), 1)
        self.assertIn("ev-contract-c-03", ids)
        self.assertIn("ev-contract-c-05", ids)
        self.assertEqual(analyze_evidence(enriched, self.clauses), result)

    def test_missing_estimate(self):
        self.store["evidences"].remove(self.estimate)
        self.store["evidences"].append(_evidence("ev-estimate-check", "form", check_type="file_presence", exists=False))
        decision = self.analyze()["decision"]
        self.assertEqual((decision["decision"], decision["route"]), ("human_review", "human_review"))
        self.assertEqual(decision["fraud_score"], 0)
        self.assertIn("ev-estimate-check", decision["citations"])
        self.assertIn("ev-contract-c-03", decision["citations"])
        self.assertNotIn("ev-pdf-estimate", decision["citations"])

    def test_material_contradiction(self):
        self.estimate["attributes"]["estimate_date"] = "2025-01-31"
        decision = self.analyze()["decision"]
        self.assertEqual(decision["route"], "fraud_review")
        self.assertEqual(decision["fraud_score"], 0.5)
        self.assertIn("ev-contract-c-04", decision["citations"])

    def test_mechanical_exclusion_selected_from_incident_type(self):
        self.form["attributes"]["incident"].update(type="mechanical_failure", description="Panne moteur sans collision.")
        decision = self.analyze()["decision"]
        self.assertEqual(decision["decision"], "not_covered")
        self.assertIn("ev-contract-c-02", decision["citations"])

    def test_missing_required_clause(self):
        clauses = tuple(clause for clause in self.clauses if clause.clause_id != "C-05")
        decision = self.analyze(clauses)["decision"]
        self.assertEqual(decision["route"], "human_review")
        self.assertIsNone(decision["eligible_amount_eur"])
        self.assertNotIn("ev-contract-c-05", decision["citations"])

    def test_contract_evidence_conflict(self):
        conflicting = clause_to_evidence(self.clauses[0])
        conflicting["attributes"]["text"] = "Different text."
        self.store["evidences"].append(conflicting)
        self.assert_pipeline_error("contract_retrieval", "contract_evidence_conflict")
        self.assertEqual(conflicting["attributes"]["text"], "Different text.")

    def test_input_validation(self):
        self.form["source_type"] = "pdf"
        self.assert_pipeline_error("input_validation", "invalid_evidence_role")
        self.form["source_type"] = "form"
        del self.store["domain"]
        self.assert_pipeline_error("input_validation", "evidence_store_invalid")

    def test_invalid_contract_argument(self):
        with self.assertRaises(DecisionPipelineError) as error:
            analyze_evidence(self.store, ["contract.md"])
        self.assertEqual((error.exception.stage, error.exception.code), ("input_validation", "invalid_contract_clauses"))

    def test_fraud_conflict_retains_original_code(self):
        self.store["fraud"] = {"score": 0.5, "signals": ["EXTERNAL_SIGNAL"]}
        self.assert_pipeline_error("risk_assessment", "fraud_conflict")

    def test_no_citable_evidence_retains_arbitration_error(self):
        self.store["evidences"].clear()
        with self.assertRaises(DecisionPipelineError) as error:
            analyze_evidence(self.store, ())
        self.assertEqual((error.exception.stage, error.exception.code), ("arbitration", "no_citable_evidence"))

    def test_no_input_mutation_or_file_access(self):
        before = deepcopy(self.store)
        clauses = list(self.clauses)
        clauses_before = list(clauses)
        with patch("builtins.open", side_effect=AssertionError("unexpected file access")), patch(
            "pathlib.Path.open", side_effect=AssertionError("unexpected file access")
        ):
            result = self.analyze(clauses)
        self.assertEqual(clauses, clauses_before)
        result["evidence_store"]["evidences"][0]["attributes"]["incident"]["description"] = "Modified output."
        self.assertEqual(self.store, before)

    def test_v1_evidence_store_example(self):
        path = Path(__file__).resolve().parents[1] / "proposals" / "formats" / "evidence-store.example.json"
        self.store = json.loads(path.read_text(encoding="utf-8-sig"))
        original_evidence = deepcopy(self.store["evidences"])
        result = self.analyze()
        self.assertEqual(result["evidence_store"]["evidences"], original_evidence)
        self.assertEqual(result["decision"]["decision"], "covered")
        self.assertEqual(result["decision"]["route"], "automatic")
        self.assertEqual(result["decision"]["eligible_amount_eur"], 1550)
