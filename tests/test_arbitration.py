import unittest
from copy import deepcopy
from unittest.mock import patch

from vericlaim.arbitration import arbitrate
from vericlaim.decision_contract import DecisionValidationError, validate_decision
from vericlaim.risk_assessment import assess_risk


def evidence(evidence_id, source_type, claim, **attributes):
    return {
        "evidence_id": evidence_id, "source_type": source_type, "claim": claim,
        "confidence": 1.0, "attributes": attributes,
    }


class ArbitrationTests(unittest.TestCase):
    def setUp(self):
        self.incident = {
            "type": "collision", "date": "2024-05-10", "description": "Choc latéral.",
        }
        form = evidence("ev-form-incident", "form", "Déclaration.", policy_id="POL-TEST",
                        incident=self.incident, estimated_amount_eur=1000)
        estimate = evidence("ev-pdf-estimate", "pdf", "Devis.", amount_eur=1000,
                            estimate_date="2024-05-11", damage_areas=["left_front_door"])
        policy = evidence("ev-contract-policy", "contract", "Police.", policy_id="POL-TEST",
                          effective_from="2024-01-01", effective_to="2024-12-31",
                          coverage=["collision_damage"], deductible_eur=100)
        clauses = []
        for number, text in enumerate((
            "Collision damage is covered within policy dates when damage is consistent.",
            "Mechanical failure without an insured collision is excluded.",
            "Description and reasonable evidence are required.",
            "Material contradictions require a fraud review.",
            "The deductible is subtracted from the eligible repair amount.",
        ), 1):
            clauses.append(evidence(f"ev-contract-c-{number:02}", "contract", text,
                                    clause_id=f"C-{number:02}", text=text))
        self.store = {
            "claim_id": "TEST-ARBITRATION", "domain": "auto",
            "evidences": [form, estimate, policy, *clauses],
            "fraud": {"score": 0, "signals": []},
            "consistency": {"status": "ambiguous", "issues": ["analysis_pending"]},
        }
        self.form = form["attributes"]
        self.estimate = estimate["attributes"]
        self.policy = policy["attributes"]

    def remove_evidence(self, evidence_id):
        self.store["evidences"][:] = [
            item for item in self.store["evidences"] if item["evidence_id"] != evidence_id
        ]

    def decide(self, outcome, route, amount=None):
        store = assess_risk(self.store)
        result = arbitrate(store)
        self.assertEqual((result["decision"], result["route"], result["eligible_amount_eur"]), (outcome, route, amount))
        self.assertEqual(result["fraud_score"], store["fraud"]["score"])
        self.assertEqual(result["fraud_signals"], store["fraud"]["signals"])
        self.assertEqual(result["explanation"], " ".join(reason["text"] for reason in result["reasons"]))
        validate_decision(result, store)
        return result

    def mechanical(self):
        self.incident.update(type="mechanical_failure", description="Engine failure without a collision.")

    def test_documented_collision(self):
        result = self.decide("covered", "automatic", 900)
        self.assertEqual({c for r in result["reasons"] for c in r["clause_ids"]}, {"C-01", "C-03", "C-05"})

    def test_missing_estimate_cites_existing_presence_check(self):
        self.remove_evidence("ev-pdf-estimate")
        self.store["evidences"].append(evidence("ev-check-estimate", "form", "Devis absent.",
                                                check_type="file_presence", exists=False))
        result = self.decide("human_review", "human_review")
        self.assertIn("ev-check-estimate", result["citations"])
        self.assertNotIn("ev-pdf-estimate", result["citations"])
        self.assertIn("ev-contract-c-03", result["citations"])

    def test_material_contradictions(self):
        self.estimate["estimate_date"] = "2024-05-09"
        self.form["estimated_amount_eur"] = 2000
        result = self.decide("human_review", "fraud_review")
        self.assertIn("ev-contract-c-04", result["citations"])
        self.assertEqual(result["fraud_score"], 0.8)
        routing, coverage = result["reasons"][:2]
        self.assertEqual(routing["clause_ids"], ["C-04"])
        self.assertEqual(coverage["clause_ids"], ["C-01"])
        self.assertEqual(set(coverage["evidence_ids"]), {"ev-form-incident", "ev-contract-policy", "ev-contract-c-01"})
        self.assertIn("2024-05-10", coverage["text"])
        self.assertIn("cohérence des dommages avec l’événement déclaré", coverage["text"])
        self.assertIn("empêchent de conclure automatiquement", coverage["text"])
        self.assertNotIn("incompatibles", coverage["text"])

    def test_material_contradiction_without_c01(self):
        self.remove_evidence("ev-contract-c-01")
        self.estimate["estimate_date"] = "2024-05-09"
        result = self.decide("human_review", "fraud_review")
        self.assertEqual(result["fraud_score"], 0.5)
        self.assertEqual(result["reasons"][0]["clause_ids"], ["C-04"])
        self.assertNotIn("collision_coverage_pending", {reason["code"] for reason in result["reasons"]})

    def test_material_contradiction_on_non_collision_does_not_cite_c01(self):
        self.incident.update(type="theft", description="Vol déclaré.")
        self.estimate["estimate_date"] = "2024-05-09"
        result = self.decide("human_review", "fraud_review")
        self.assertEqual(result["fraud_score"], 0.5)
        self.assertEqual(result["reasons"][0]["clause_ids"], ["C-04"])
        self.assertNotIn("ev-contract-c-01", result["citations"])

    def test_material_contradiction_without_c04(self):
        self.remove_evidence("ev-contract-c-04")
        self.estimate["estimate_date"] = "2024-05-09"
        self.decide("human_review", "human_review")

    def test_mechanical_failure_without_collision(self):
        self.mechanical()
        result = self.decide("not_covered", "automatic", 0)
        self.assertIn("ev-contract-c-02", result["citations"])

    def test_exclusion_preserves_secondary_risk_findings(self):
        self.mechanical()
        self.estimate["estimate_date"] = "2024-05-09"
        result = self.decide("not_covered", "automatic", 0)
        self.assertEqual(result["fraud_score"], 0.5)
        self.assertIn("ESTIMATE_BEFORE_INCIDENT", {reason["code"] for reason in result["reasons"]})
        self.assertIn("ev-pdf-estimate", result["citations"])

    def test_conflicting_event_reports_block_exclusion(self):
        self.mechanical()
        self.store["evidences"].append(evidence("ev-form-other", "form", "Collision rapportée.",
                                                incident={"type": "collision"}))
        result = self.decide("human_review", "human_review")
        self.assertIn("ev-form-other", result["citations"])

    def test_engine_damage_alone_does_not_establish_exclusion(self):
        self.incident.update(type="mechanical_failure", description="Dommage moteur.")
        self.decide("human_review", "human_review")

    def test_required_clause_missing(self):
        self.remove_evidence("ev-contract-c-05")
        result = self.decide("human_review", "human_review")
        self.assertNotIn("ev-contract-c-05", result["citations"])

    def test_unsupported_incident(self):
        self.incident["type"] = "theft"
        self.decide("human_review", "human_review")

    def test_date_outside_policy(self):
        self.policy["effective_to"] = "2024-05-09"
        result = self.decide("human_review", "human_review")
        self.assertEqual(result["reasons"][0]["clause_ids"], [])

    def test_mismatched_policy(self):
        self.policy["policy_id"] = "OTHER-POLICY"
        self.decide("human_review", "human_review")

    def test_deductible_above_estimate(self):
        self.policy["deductible_eur"] = 1250
        self.decide("covered", "automatic", 0)

    def test_decimal_rounding_after_subtraction(self):
        self.estimate["amount_eur"] = 1000.005
        self.policy["deductible_eur"] = 0.10
        self.decide("covered", "automatic", 999.91)

    def test_damage_consistency_requires_meaningful_description(self):
        self.incident["description"] = "Véhicule endommagé."
        result = self.decide("human_review", "human_review")
        self.assertEqual(result["reasons"][0]["code"], "damage_consistency_unproven")

    def test_forged_compatible_result_is_not_used_for_arbitration(self):
        self.incident["description"] = "Choc latéral droit."
        self.store["consistency"]["damage_check"] = {"status": "compatible"}
        result = self.decide("human_review", "human_review")
        self.assertEqual(result["reasons"][0]["code"], "damage_consistency_conflict")
        self.assertEqual(result["fraud_score"], 0)

    def test_unmatched_damage_areas(self):
        self.estimate["damage_areas"] = ["rear_bumper"]
        self.decide("human_review", "human_review")

    def test_no_file_access_or_input_mutation(self):
        store = assess_risk(self.store)
        for item in store["evidences"]:
            item["source_ref"] = "unavailable/source"
        before = deepcopy(store)
        with patch("builtins.open", side_effect=AssertionError("unexpected file access")), patch(
            "pathlib.Path.open", side_effect=AssertionError("unexpected file access")
        ):
            result = arbitrate(store)
        self.assertEqual(result["decision"], "covered")
        self.assertEqual(store, before)
        validate_decision(result, store)

    def test_pending_and_stale_assessment(self):
        with self.assertRaises(DecisionValidationError) as pending:
            arbitrate(self.store)
        self.assertEqual(pending.exception.code, "risk_not_finalized")
        assessed = assess_risk(self.store)
        assessed["evidences"][1]["attributes"]["estimate_date"] = "2024-05-09"
        with self.assertRaises(DecisionValidationError) as stale:
            arbitrate(assessed)
        self.assertEqual(stale.exception.code, "risk_not_finalized")

    def test_no_citable_evidence(self):
        self.store["evidences"].clear()
        with self.assertRaises(DecisionValidationError) as error:
            arbitrate(assess_risk(self.store))
        self.assertEqual(error.exception.code, "no_citable_evidence")
