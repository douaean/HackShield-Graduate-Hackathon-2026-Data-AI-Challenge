import json
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from vericlaim.damage_consistency import assess_damage_consistency, check_damage_consistency
from vericlaim.risk_assessment import assess_risk


class DamageConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.incident = {"description": "Choc latéral au stationnement.", "date": "2025-05-10"}
        self.estimate = {"damage_areas": ["left_front_door"], "estimate_date": "2025-05-11", "amount_eur": 1000}
        self.store = {
            "claim_id": "DAMAGE-TEST",
            "domain": "auto",
            "evidences": [
                {"evidence_id": "ev-form-incident", "source_type": "form", "claim": "Formulaire.",
                 "confidence": 1, "attributes": {"incident": self.incident, "estimated_amount_eur": 1000,
                                                 "policy_id": "TEST-POLICY"}},
                {"evidence_id": "ev-pdf-estimate", "source_type": "pdf", "claim": "Devis.",
                 "confidence": 1, "attributes": self.estimate},
                {"evidence_id": "ev-contract-policy", "source_type": "contract", "claim": "Police.",
                 "confidence": 1, "attributes": {"policy_id": "TEST-POLICY"}},
            ],
            "fraud": {"score": 0, "signals": []},
            "consistency": {"status": "ambiguous", "issues": ["analysis_pending"]},
        }

    def test_lateral_impact_does_not_inherit_estimate_side(self):
        for description in ("Choc latéral au stationnement.", "Lateral impact while parking."):
            with self.subTest(description=description):
                self.incident["description"] = description
                result = check_damage_consistency(self.store)
                self.assertEqual(result["status"], "compatible")
                self.assertEqual(result["rule"], "shared_general_zone")
                self.assertEqual(result["observations"]["declared"]["sides"], [])
                self.assertEqual(result["observations"]["estimate"]["sides"], ["left"])
                self.assertIn("side", result["unchecked_dimensions"])

    def test_opposite_sides_in_the_same_general_zone(self):
        self.incident["description"] = "Right-side impact while parking."
        self.estimate["damage_areas"] = ["portière avant gauche"]
        result = check_damage_consistency(self.store)
        self.assertEqual(result["status"], "contradictory")
        self.assertEqual(result["rule"], "opposite_sides")

    def test_unrelated_side_mention_does_not_set_declared_side(self):
        self.incident["description"] = "Choc latéral, véhicule garé côté droit."
        result = check_damage_consistency(self.store)
        self.assertEqual(result["status"], "compatible")
        self.assertEqual(result["observations"]["declared"]["sides"], [])

    def test_vague_or_negated_descriptions(self):
        for description in ("Véhicule endommagé.", "Pas de choc latéral.", "Possible side impact."):
            with self.subTest(description=description):
                self.incident["description"] = description
                self.assertEqual(check_damage_consistency(self.store)["status"], "insufficient")

    def test_unknown_parts_are_unclassified_even_with_a_known_part(self):
        for parts in (["unknown_left_component"], ["left_front_door", "unknown_left_component"]):
            with self.subTest(parts=parts):
                self.estimate["damage_areas"] = parts
                result = check_damage_consistency(self.store)
                self.assertEqual(result["status"], "insufficient")
                self.assertEqual(result["observations"]["estimate"]["unknown_parts"], ["unknown_left_component"])

    def test_partial_or_mixed_locations_do_not_imply_a_contradiction(self):
        self.incident["description"] = "Choc latéral droit."
        for parts in (["left_front_door", "right_front_door"], ["rear_bumper"]):
            with self.subTest(parts=parts):
                self.estimate["damage_areas"] = parts
                self.assertEqual(check_damage_consistency(self.store)["status"], "insufficient")

    def test_missing_or_wrong_source(self):
        estimate = self.store["evidences"].pop(1)
        result = check_damage_consistency(self.store)
        self.assertEqual(result["status"], "insufficient")
        self.assertEqual(result["evidence_ids"], ["ev-form-incident"])
        estimate["source_type"] = "form"
        self.store["evidences"].append(estimate)
        self.assertEqual(check_damage_consistency(self.store), result)

    def test_schema_citations_no_file_access_and_no_mutation(self):
        self.store["evidences"][1]["source_ref"] = "unavailable/estimate"
        before = deepcopy(self.store)
        with patch("builtins.open", side_effect=AssertionError("unexpected file access")), patch(
            "pathlib.Path.open", side_effect=AssertionError("unexpected file access")
        ):
            enriched = assess_damage_consistency(self.store)
        self.assertEqual(self.store, before)
        result = enriched["consistency"]["damage_check"]
        self.assertEqual(result["evidence_ids"], ["ev-form-incident", "ev-pdf-estimate"])
        schema_path = Path(__file__).resolve().parents[1] / "contracts" / "evidence-store.schema.json"
        Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(enriched)
        result["observations"]["estimate"]["parts"].append("test")
        self.assertEqual(self.store, before)

    def test_idempotence_and_independent_risk_results(self):
        self.estimate["estimate_date"] = "2025-05-09"
        risk = assess_risk(self.store)
        enriched = assess_damage_consistency(risk)
        self.assertEqual(enriched, assess_damage_consistency(enriched))
        self.assertEqual(enriched, assess_risk(enriched))
        self.assertEqual(enriched["fraud"], risk["fraud"])
        self.assertEqual(enriched["consistency"]["issues"], risk["consistency"]["issues"])
