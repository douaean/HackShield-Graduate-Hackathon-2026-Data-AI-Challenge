from copy import deepcopy
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from vericlaim import scenario_audit
from vericlaim.decision_pipeline import DecisionPipelineError


class ScenarioAuditTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.data = self.root / "data"
        self.out = self.root / "audit"
        self.contract = scenario_audit._CONTRACT
        (self.data / self.contract).parent.mkdir(parents=True)
        project = Path(__file__).resolve().parents[1]
        copyfile(project / "data" / self.contract, self.data / self.contract)
        self.claim = {
            "claim_id": "TEST-CASE", "policy_id": "TEST-POLICY", "estimated_amount_eur": 520,
            "incident": {"date": "2025-02-01", "type": "collision", "description": "Choc latéral."},
            "attachments": ["../sample-claim/test-estimate.txt"],
        }
        self.policy = {"policy_id": "TEST-POLICY", "effective_from": "2025-01-01", "effective_to": "2025-12-31",
                       "coverage": ["collision_damage"], "deductible_eur": 70}
        self.estimate = Path("sample-claim/test-estimate.txt")
        (self.data / self.estimate).parent.mkdir()
        (self.data / self.estimate).write_text(
            "Reference: TEST\nDate du devis: 2025-02-02\nMontant total TTC: 520 EUR\nZone: portière avant gauche",
            encoding="utf-8",
        )
        self.write_manifests()

    def write_manifests(self):
        for path, values in ((scenario_audit._CLAIMS, [self.claim]), (scenario_audit._POLICIES, [self.policy])):
            (self.data / path).write_text(json.dumps(values), encoding="utf-8")

    def run_audit(self):
        folder = scenario_audit.audit_claim(self.claim["claim_id"], self.out, data_root=self.data)
        return folder, json.loads((folder / "audit.json").read_text(encoding="utf-8"))

    def test_three_scenarios_copy_isolation_and_original_fingerprints(self):
        orig = {path.relative_to(self.data): path.read_bytes() for path in self.data.rglob("*") if path.is_file()}
        folder, result = self.run_audit()
        self.assertEqual(result["counts"], {"réussi": 3, "échoué": 0, "non applicable": 0, "erreur technique": 0})
        self.assertTrue(result["originals_unchanged"])
        self.assertEqual(result["original_inputs_sha256"]["before"], result["original_inputs_sha256"]["after"])
        self.assertEqual(orig, {path.relative_to(self.data): path.read_bytes() for path in self.data.rglob("*") if path.is_file()})
        removed, renamed, deductible = result["scenarios"]
        self.assertEqual(removed["observed"]["route"], "human_review")
        self.assertIsNone(removed["observed"]["eligible_amount_eur"])
        self.assertEqual(removed["observed"]["fraud_signals"], [])
        self.assertTrue(removed["checks"]["contrôle de présence cité"])
        self.assertEqual(renamed["observed"]["claim_id"], "TEST-CASE-AUDIT")
        self.assertEqual(renamed["observed"]["eligible_amount_eur"], 450)
        self.assertEqual(deductible["observed"]["eligible_amount_eur"], 350)
        self.assertTrue(deductible["checks"]["franchise de la police modifiée citée"])
        for case in ("reference", *scenario_audit._SCENARIOS):
            case_dir = folder / case
            snapshot = case_dir / "inputs/data"
            self.assertEqual((snapshot / self.estimate).is_file(), case != "devis-supprime")
            claim, = json.loads((snapshot / scenario_audit._CLAIMS).read_text(encoding="utf-8"))
            policy, = json.loads((snapshot / scenario_audit._POLICIES).read_text(encoding="utf-8"))
            self.assertEqual(claim, {**self.claim, "claim_id": "TEST-CASE-AUDIT"} if case == "identifiant-change" else self.claim)
            self.assertEqual(policy, {**self.policy, "deductible_eur": 170} if case == "franchise-augmentee" else self.policy)
            self.assertTrue((case_dir / "decision.json").is_file())
            self.assertTrue((case_dir / "evidence-store.json").is_file())
        other, _ = self.run_audit()
        self.assertNotEqual(folder, other)
        self.assertTrue((folder / "audit.json").is_file())

    def test_uncovered_reference_skips_deletion_and_deductible(self):
        self.claim["attachments"] = []
        self.write_manifests()
        _, result = self.run_audit()
        self.assertEqual(result["baseline"]["route"], "human_review")
        self.assertEqual([case["status"] for case in result["scenarios"]], ["non applicable", "réussi", "non applicable"])
        self.assertEqual(result["counts"]["non applicable"], 2)
        self.assertEqual(result["counts"]["réussi"], 1)

    def test_property_failure_is_detected_and_other_scenarios_continue(self):
        actual = scenario_audit.run_claim

        def run(claim_id, output, *, data_root):
            result = actual(claim_id, output, data_root=data_root)
            if output.name == "identifiant-change":
                result = deepcopy(result)
                result["decision"]["eligible_amount_eur"] += 1
            return result

        with patch.object(scenario_audit, "run_claim", side_effect=run):
            _, result = self.run_audit()
        self.assertEqual([case["status"] for case in result["scenarios"]], ["réussi", "échoué", "réussi"])
        self.assertTrue(result["scenarios"][1]["differences"]["eligible_amount_eur"]["changed"])

    def test_technical_error_is_retained_and_other_scenarios_continue(self):
        actual = scenario_audit.run_claim

        def run(claim_id, output, *, data_root):
            if output.name == "devis-supprime":
                raise DecisionPipelineError("risk_assessment", "test_error", "Échec simulé.")
            return actual(claim_id, output, data_root=data_root)

        with patch.object(scenario_audit, "run_claim", side_effect=run):
            folder, result = self.run_audit()
        self.assertEqual([case["status"] for case in result["scenarios"]], ["erreur technique", "réussi", "réussi"])
        error = json.loads((folder / "devis-supprime/error.json").read_text(encoding="utf-8"))
        self.assertEqual((error["stage"], error["code"]), ("risk_assessment", "test_error"))
        self.assertTrue(result["originals_unchanged"])
