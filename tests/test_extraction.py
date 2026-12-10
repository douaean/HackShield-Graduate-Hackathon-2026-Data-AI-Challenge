import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from vericlaim.extraction.estimate_extractor import EstimateExtractionError, parse_estimate
from vericlaim.input_validation import InputError, load_claim_input


class EstimateExtractionTests(unittest.TestCase):
    def setUp(self):
        self.text = (
            "Référence: TEST-892\nDate du devis: 2025-03-09\n"
            "Montant total TTC: 2 410,75 EUR\nZones: portière arrière droite et aile avant droite"
        )

    def test_parse_distinct_estimate_values(self):
        evidence = parse_estimate(self.text, "data/test.txt")
        self.assertEqual(evidence["source_ref"], "data/test.txt")
        self.assertEqual(evidence["source_type"], "pdf")
        self.assertEqual(evidence["attributes"], {
            "document_format": "text/plain", "reference": "TEST-892",
            "estimate_date": "2025-03-09", "amount_eur": 2410.75, "currency": "EUR",
            "damage_areas": ["right_rear_door", "right_front_wing"],
            "damage_areas_raw": ["portière arrière droite", "aile avant droite"],
        })

    def test_invalid_amount_date_and_currency(self):
        for old, new in (("2 410,75", "illisible"), ("2025-03-09", "2025-02-30"), ("EUR", "USD")):
            with self.subTest(field=old):
                with self.assertRaises(EstimateExtractionError):
                    parse_estimate(self.text.replace(old, new), "data/test.txt")

    def test_unknown_part_is_preserved(self):
        text = self.text.replace("aile avant droite", "Pièce mystère côté droit")
        self.assertEqual(
            parse_estimate(text, "data/test.txt")["attributes"]["damage_areas"],
            ["right_rear_door", "Pièce mystère côté droit"],
        )


class InputValidationTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name) / "data"
        self.dataset = self.data / "synthetic-dataset"
        self.dataset.mkdir(parents=True)
        self.claim = {"claim_id": "TEST", "policy_id": "POL", "attachments": []}
        self.policies = [{"policy_id": "POL"}]

    def write_sources(self, claims=None):
        (self.dataset / "claims.json").write_text(json.dumps([self.claim] if claims is None else claims), encoding="utf-8")
        (self.dataset / "policies.json").write_text(json.dumps(self.policies), encoding="utf-8")

    def assert_input_error(self, code, claim_id="TEST"):
        with self.assertRaises(InputError) as error:
            load_claim_input(self.data, claim_id)
        self.assertEqual((error.exception.stage, error.exception.code), ("input_validation", code))

    def test_unknown_claim_and_policy(self):
        self.write_sources()
        self.assert_input_error("unknown_claim_id", "ABSENT")
        self.policies = [{"policy_id": "OTHER"}]
        self.write_sources()
        self.assert_input_error("policy_not_found")

    def test_duplicate_claims_and_policies(self):
        self.write_sources([self.claim, self.claim.copy()])
        self.assert_input_error("duplicate_claim_id")
        self.policies *= 2
        self.write_sources()
        self.assert_input_error("duplicate_policy_id")

    def test_invalid_json(self):
        self.write_sources()
        (self.dataset / "claims.json").write_text("[invalid", encoding="utf-8")
        self.assert_input_error("invalid_json")

    def test_valid_parent_reference_and_missing_file(self):
        self.claim["attachments"] = ["../sample-claim/estimate.txt"]
        self.write_sources()
        attachment, = load_claim_input(self.data, "TEST").attachments
        self.assertEqual(attachment.reference, "data/sample-claim/estimate.txt")
        self.assertFalse(attachment.exists)
        attachment.path.parent.mkdir()
        attachment.path.write_text("text", encoding="utf-8")
        attachment, = load_claim_input(self.data, "TEST").attachments
        self.assertTrue(attachment.exists)

    def test_attachment_cannot_escape_data_root(self):
        for reference in ("../../outside.txt", r"..\..\outside.txt", "C:/outside.txt", "/outside.txt"):
            with self.subTest(reference=reference):
                self.claim["attachments"] = [reference]
                self.write_sources()
                self.assert_input_error("attachment_outside_data")
