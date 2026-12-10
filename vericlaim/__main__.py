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
    parser.add_argument("--rag", action="store_true", help="Analyser les clauses retrouvées avec Ollama, sans laisser le modèle prendre la décision.")
    parser.add_argument("--model", help="Modèle Ollama (par défaut : OLLAMA_MODEL ou qwen2.5:1.5b).")
    args = parser.parse_args(argv)
    try:
        result = run_claim(
            args.claim_id, args.output_dir, overwrite=args.overwrite,
            use_rag=args.rag, rag_model=args.model,
        )
    except (DecisionPipelineError, InputError) as error:
        print(json.dumps({"stage": error.stage, "code": error.code, "message": error.message}), file=sys.stderr)
        return 1
    decision = result["decision"]
    summary = {key: decision[key] for key in ("claim_id", "decision", "route", "eligible_amount_eur")}
    if "contract_rag" in result["evidence_store"]:
        summary["contract_rag_status"] = result["evidence_store"]["contract_rag"]["status"]
        summary["rag_model"] = result["evidence_store"]["contract_rag"]["model"]
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
