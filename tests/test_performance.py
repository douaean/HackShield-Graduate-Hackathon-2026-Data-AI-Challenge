import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from vericlaim import performance


class PerformanceTests(unittest.TestCase):
    def test_latency_statistics_use_nearest_rank_and_exclude_empty_samples(self):
        self.assertEqual(performance._statistics(list(range(20, 0, -1))), {
            "mean_ms": 10.5, "median_ms": 10.5, "p95_ms": 19,
        })
        self.assertEqual(performance._statistics([7]), {"mean_ms": 7, "median_ms": 7, "p95_ms": 7})
        self.assertEqual(performance._statistics([]), {"mean_ms": None, "median_ms": None, "p95_ms": None})

    def test_failed_attempt_is_exported_and_counted_separately(self):
        decision = {
            "decision": "human_review", "route": "human_review", "eligible_amount_eur": None,
            "fraud_score": 0, "fraud_signals": [],
        }
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dataset = root / "synthetic-dataset"
            dataset.mkdir()
            (dataset / "claims.json").write_text(json.dumps([{"claim_id": "TEST"}]), encoding="utf-8")
            with (
                patch.object(performance, "_REPETITIONS", 2),
                patch.object(performance, "run_claim", side_effect=[
                    {"decision": decision}, OSError("simulated failure"), {"decision": decision},
                ]) as runner,
                patch.object(performance, "perf_counter", side_effect=[0, 0.125, 1, 1.250, 2, 2.500]),
            ):
                run_dir, summary = performance.benchmark(root / "runs", data_root=root)
            with (run_dir / "attempts.csv").open(encoding="utf-8", newline="") as source:
                rows = list(csv.DictReader(source))

        self.assertEqual(runner.call_count, 3)
        self.assertEqual(len({call.args[1] for call in runner.call_args_list}), 3)
        self.assertEqual([(row["phase"], row["status"]) for row in rows], [
            ("warmup", "success"), ("measured", "error"), ("measured", "success"),
        ])
        self.assertEqual(rows[1]["error_type"], "OSError")
        self.assertEqual(float(rows[1]["duration_ms"]), 250)
        claim = summary["claims"]["TEST"]
        self.assertEqual(claim["warmup"]["attempts"], 1)
        self.assertEqual((claim["measured"]["attempts"], claim["measured"]["successes"], claim["measured"]["errors"]), (2, 1, 1))
        self.assertEqual(claim["measured"]["error_latency"]["p95_ms"], 250)
        self.assertEqual(claim["measured"]["success_latency"]["p95_ms"], 500)
