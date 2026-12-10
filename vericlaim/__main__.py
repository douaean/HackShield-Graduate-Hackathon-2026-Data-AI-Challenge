"""Command-line entry point for the synthetic workflow."""

import argparse
import json
from pathlib import Path
import sys

from .decision_pipeline import DecisionPipelineError
from .input_validation import InputError
from .orchestrator import run_claim


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Traiter un dossier automobile du jeu synthétique VeriClaim.")
    parser.add_argument("--claim-id", required=True, help="Identifiant du dossier synthétique à sélectionner.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Répertoire des trois sorties JSON.")
    parser.add_argument("--overwrite", action="store_true", help="Autoriser le remplacement des résultats existants.")
    args = parser.parse_args(argv)
    try:
        result = run_claim(args.claim_id, args.output_dir, overwrite=args.overwrite)
    except (DecisionPipelineError, InputError) as error:
        print(json.dumps({"stage": error.stage, "code": error.code, "message": error.message}), file=sys.stderr)
        return 1
    decision = result["decision"]
    print(json.dumps({key: decision[key] for key in ("claim_id", "decision", "route", "eligible_amount_eur")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
