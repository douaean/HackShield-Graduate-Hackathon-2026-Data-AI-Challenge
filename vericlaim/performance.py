"""Measure the real lexical VeriClaim workflow without consulting evaluation labels."""

import argparse
import csv
from datetime import datetime, timezone
import json
from math import ceil
import os
from pathlib import Path
import platform
from statistics import mean, median
from tempfile import TemporaryDirectory, mkdtemp
from time import perf_counter

from .orchestrator import _DATA_ROOT, run_claim


_REPETITIONS = 20
_FIELDS = ("decision", "route", "eligible_amount_eur", "fraud_score", "fraud_signals")


def _statistics(durations):
    if not durations:
        return {"mean_ms": None, "median_ms": None, "p95_ms": None}
    ordered = sorted(durations)
    return {
        "mean_ms": mean(ordered),
        "median_ms": median(ordered),
        "p95_ms": ordered[ceil(0.95 * len(ordered)) - 1],
    }


def _attempt(claim_id, phase, index, data_root):
    with TemporaryDirectory(prefix="vericlaim-performance-") as directory:
        destination = Path(directory) / "export"
        started = perf_counter()
        try:
            result = run_claim(claim_id, destination, data_root=data_root)
        except Exception as error:
            elapsed = perf_counter() - started
            return {
                "claim_id": claim_id, "phase": phase, "attempt": index, "duration_ms": elapsed * 1000,
                "status": "error", "error_type": type(error).__name__,
                "error_stage": getattr(error, "stage", "execution"),
                "error_code": getattr(error, "code", "unexpected_error"),
            }
        elapsed = perf_counter() - started
        return {
            "claim_id": claim_id, "phase": phase, "attempt": index, "duration_ms": elapsed * 1000,
            "status": "success", **{field: result["decision"][field] for field in _FIELDS},
        }


def _phase_summary(rows):
    successes = [row["duration_ms"] for row in rows if row["status"] == "success"]
    errors = [row["duration_ms"] for row in rows if row["status"] == "error"]
    return {
        "attempts": len(rows), "successes": len(successes), "errors": len(errors),
        "success_latency": _statistics(successes), "error_latency": _statistics(errors),
    }


def _summarize(rows):
    successes = [row for row in rows if row["status"] == "success"]
    first = successes[0] if successes else None
    mismatches = [
        {"phase": row["phase"], "attempt": row["attempt"],
         "fields": [field for field in _FIELDS if row[field] != first[field]]}
        for row in successes[1:] if any(row[field] != first[field] for field in _FIELDS)
    ]
    return {
        "warmup": _phase_summary([row for row in rows if row["phase"] == "warmup"]),
        "measured": _phase_summary([row for row in rows if row["phase"] == "measured"]),
        "stability": {
            "successful_attempts_compared": len(successes),
            "stable": not mismatches if len(successes) >= 2 else None,
            "reference_values": {field: first[field] for field in _FIELDS} if first else None,
            "mismatches": mismatches,
        },
    }


def benchmark(output_root: Path, *, data_root: Path = _DATA_ROOT) -> tuple[Path, dict]:
    """Run one warm-up and twenty sequential measured attempts for every manifest claim."""
    manifest = data_root / "synthetic-dataset" / "claims.json"
    claim_ids = [row["claim_id"] for row in json.loads(manifest.read_text(encoding="utf-8-sig"))]
    if not claim_ids or len(claim_ids) != len(set(claim_ids)):
        raise ValueError("Le manifeste doit contenir des identifiants uniques.")
    output_root.mkdir(parents=True, exist_ok=True)
    run_dir = Path(mkdtemp(prefix="run-", dir=output_root))
    summary = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python": platform.python_version(), "system": platform.system(),
            "release": platform.release(), "version": platform.version(),
            "architecture": platform.machine(), "processor": platform.processor() or None,
            "logical_cpus": os.cpu_count(),
        },
        "warmup_per_claim": 1,
        "measured_per_claim": _REPETITIONS,
        "clock": "perf_counter",
        "scope": "from run_claim invocation to return or exception, including export",
        "p95": "nearest rank: sorted sample at 1-based position ceil(0.95 * n)",
    }
    rows = [_attempt(claim_id, "warmup", 1, data_root) for claim_id in claim_ids]
    for claim_id in claim_ids:
        for index in range(1, _REPETITIONS + 1):
            rows.append(_attempt(claim_id, "measured", index, data_root))

    summary["claims"] = {
        claim_id: _summarize([row for row in rows if row["claim_id"] == claim_id])
        for claim_id in claim_ids
    }
    csv_fields = ("claim_id", "phase", "attempt", "status", "duration_ms",
                  "error_stage", "error_code", "error_type", *_FIELDS)
    with (run_dir / "attempts.csv").open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=csv_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: json.dumps(value) if key in ("eligible_amount_eur", "fraud_signals") else value
                for key, value in row.items()
            })
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return run_dir, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mesurer la performance du parcours local de VeriClaim.")
    parser.add_argument("--output-dir", type=Path, default=Path("results/performance"))
    args = parser.parse_args(argv)
    run_dir, summary = benchmark(args.output_dir)
    print(run_dir.as_posix())
    return int(any(
        item["warmup"]["errors"] or item["measured"]["errors"] or item["stability"]["stable"] is not True
        for item in summary["claims"].values()
    ))


if __name__ == "__main__":
    raise SystemExit(main())
