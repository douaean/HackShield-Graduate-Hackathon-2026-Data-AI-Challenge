import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from vericlaim import evaluation


class EvaluationTests(unittest.TestCase):
    def test_complete_run_keeps_technical_failures_and_isolates_perturbation(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            dataset = data / "synthetic-dataset"
            (dataset / "contracts").mkdir(parents=True)
            contract = Path(__file__).resolve().parents[1] / "data" / evaluation._CONTRACT
            copyfile(contract, data / evaluation._CONTRACT)
            estimate = dataset / "dev.txt"
            estimate.write_text(
                "Reference: TEST\nDate du devis: 2025-02-02\nMontant total TTC: 420 EUR\nZone: portière avant gauche",
                encoding="utf-8",
            )
            claim = {
                "claim_id": "TEST-OK", "policy_id": "P", "estimated_amount_eur": 420,
                "incident": {"date": "2025-02-01", "type": "collision", "description": "Choc latéral."},
                "attachments": ["dev.txt"],
            }
            claims = [{**claim, "claim_id": "TEST-ERROR", "policy_id": "ABSENT"}, claim]
            expected = [
                {"claim_id": "TEST-ERROR", "coverage_decision": "undetermined", "route": "human_review"},
                {"claim_id": "TEST-OK", "coverage_decision": "covered", "route": "automatic", "eligible_amount_eur": 370, "fraud_risk": "high",
                 "required_citations": ["C-01", "C-05"]},
            ]
            for name, value in (
                ("claims.json", claims),
                ("expected-results.json", expected),
                ("policies.json", [{"policy_id": "P", "effective_from": "2025-01-01", "effective_to": "2025-12-31",
                                    "coverage": ["collision_damage"], "deductible_eur": 50}]),
            ):
                (dataset / name).write_text(json.dumps(value), encoding="utf-8")

            events = []
            read_json, run_claim = evaluation._read_json, evaluation.run_claim

            def read(path):
                events.append(path.name)
                return read_json(path)

            def run(claim_id, output, *, data_root):
                events.append((claim_id, (data_root / "synthetic-dataset" / "dev.txt").exists()))
                return run_claim(claim_id, output, data_root=data_root)

            with patch.object(evaluation, "_read_json", side_effect=read), patch.object(evaluation, "run_claim", side_effect=run):
                output = evaluation.evaluate(root / "runs", data_root=data)

            self.assertEqual(events, ["claims.json", ("TEST-ERROR", True), ("TEST-OK", True),
                                      "expected-results.json", ("TEST-OK", False)])
            summary = read_json(output / "summary.json")
            metrics = summary["metrics"]
            self.assertEqual(metrics["decision_accuracy"], {"count": 1, "total": 2, "rate": 0.5})
            self.assertEqual(metrics["route_accuracy"]["total"], 2)
            self.assertEqual(metrics["technical_failures"], 1)
            self.assertEqual(read_json(output / "case-01" / "error.json")["code"], "policy_not_found")
            self.assertTrue((output / "case-02" / "run-metadata.json").is_file())
            self.assertTrue(summary["cases"][1]["expected_amount_defined"])
            self.assertEqual(summary["cases"][1]["expected_fraud_risk"], "high")
            self.assertEqual(summary["cases"][1]["fraud_score"], 0)
            self.assertEqual(summary["cases"][1]["fraud_risk_comparison"], "non évaluée")
            self.assertTrue(summary["cases"][1]["passed"])
            self.assertEqual(metrics["qualitative_risk_not_evaluated"], 1)
            self.assertTrue(summary["perturbation"]["passed"])
            self.assertTrue(summary["perturbation"]["no_new_risk"])
            self.assertTrue(estimate.is_file())
            self.assertTrue((output / "cases.csv").is_file())
            report = (output / "report.md").read_text(encoding="utf-8")
            self.assertIn("high / 0.0 (non évaluée)", report)
            report.encode("cp1252")
            second_run = evaluation.evaluate(root / "runs", data_root=data)
            self.assertNotEqual(output, second_run)
            self.assertEqual(read_json(output / "summary.json"), summary)

    def test_empty_reference_denominator_is_undefined(self):
        row = evaluation._compare("TEST", {
            "error": {"stage": "execution", "code": "test_error", "message": "Échec simulé"},
            "latency_seconds": 0.1,
        }, {"coverage_decision": "undetermined", "route": "human_review"})
        self.assertEqual(row["expected_decision"], "human_review")
        self.assertIsNone(row["references_valid"])
        self.assertIsNone(evaluation._metrics([row])["reference_existence"]["rate"])
