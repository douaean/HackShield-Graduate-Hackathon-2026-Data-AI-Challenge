import contextlib
import io
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest

from vericlaim.__main__ import main
from vericlaim.decision_contract import validate_decision
from vericlaim.decision_pipeline import DecisionPipelineError
from vericlaim.orchestrator import run_claim


_ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = Path("synthetic-dataset/contracts/auto-policy-synthetic.md")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.output = self.workspace / "output"

    def test_real_synthetic_files_through_cli(self):
        with contextlib.redirect_stdout(io.StringIO()):
            status = main(["--claim-id", "CLM-SYN-001", "--output-dir", str(self.output)])
        self.assertEqual(status, 0)
        store = _read_json(self.output / "evidence-store.json")
        decision = _read_json(self.output / "decision.json")
        metadata = _read_json(self.output / "run-metadata.json")
        self.assertEqual((decision["decision"], decision["route"], decision["eligible_amount_eur"]), ("covered", "automatic", 1550))
        self.assertIs(validate_decision(decision, store), decision)
        self.assertGreater(metadata["total_seconds"], 0)
        self.assertFalse(metadata["images"][0]["analyzed"])
        self.assertNotIn("total_seconds", decision)
        form = next(e for e in store["evidences"] if e["evidence_id"] == "ev-form-incident")
        self.assertNotIn("damage_areas", form["attributes"]["incident"])

    def _fixture(self, attachments):
        data = self.workspace / "data"
        (data / _CONTRACT).parent.mkdir(parents=True, exist_ok=True)
        copyfile(_ROOT / "data" / _CONTRACT, data / _CONTRACT)
        dataset = data / "synthetic-dataset"
        (dataset / "claims.json").write_text(json.dumps([{
            "claim_id": "TEST-RUN", "policy_id": "POLICY", "estimated_amount_eur": 900,
            "incident": {"date": "2025-01-02", "type": "collision", "description": "Choc latéral."},
            "attachments": attachments,
        }]), encoding="utf-8")
        (dataset / "policies.json").write_text(json.dumps([{
            "policy_id": "POLICY", "effective_from": "2025-01-01", "effective_to": "2025-12-31",
            "coverage": ["collision_damage"], "deductible_eur": 50,
        }]), encoding="utf-8")
        return data

    def test_no_estimate_missing_path_and_unreadable_text(self):
        for name, attachments, unreadable, check_type in (
            ("absent", [], False, "manifest_completeness"),
            ("missing", ["estimate.txt"], False, "file_presence"),
            ("invalid", ["estimate.txt"], True, "document_readability"),
        ):
            with self.subTest(case=name):
                data = self._fixture(attachments)
                if unreadable:
                    (data / "synthetic-dataset" / "estimate.txt").write_text("Illisible pour le parseur.", encoding="utf-8")
                result = run_claim("TEST-RUN", self.workspace / name, data_root=data)
                decision = result["decision"]
                self.assertEqual(decision["route"], "human_review")
                self.assertEqual(decision["fraud_score"], 0)
                self.assertIn("ev-form-estimate-check", decision["citations"])
                proofs = {item["evidence_id"]: item for item in result["evidence_store"]["evidences"]}
                self.assertNotIn("ev-pdf-estimate", proofs)
                check = proofs["ev-form-estimate-check"]
                self.assertEqual(check["attributes"]["check_type"], check_type)
                self.assertTrue(check["source_ref"].endswith("#/0/attachments"))

    def test_existing_result_requires_overwrite(self):
        data = self._fixture([])
        run_claim("TEST-RUN", self.output, data_root=data)
        marker = self.output / "decision.json"
        marker.write_text("existing", encoding="utf-8")
        with self.assertRaises(DecisionPipelineError) as error:
            run_claim("TEST-RUN", self.output, data_root=data)
        self.assertEqual((error.exception.stage, error.exception.code), ("export", "output_exists"))
        self.assertEqual(marker.read_text(encoding="utf-8"), "existing")
        run_claim("TEST-RUN", self.output, data_root=data, overwrite=True)
        self.assertEqual(_read_json(marker)["route"], "human_review")
