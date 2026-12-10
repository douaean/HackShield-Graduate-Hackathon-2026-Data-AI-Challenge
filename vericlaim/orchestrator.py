"""Run the synthetic file-to-decision workflow and export its results."""

from dataclasses import replace
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .contract_retrieval import ContractFormatError, load_clauses
from .contract_rag import ContractRAGError, analyze_contract
from .decision_contract import DecisionValidationError, _STORE_VALIDATOR, _validate_schema
from .decision_pipeline import DecisionPipelineError, analyze_evidence
from .extraction.claim_extractor import extract_claim_evidence
from .extraction.estimate_extractor import EstimateExtractionError, parse_estimate
from .input_validation import InputError, load_claim_input


_DATA_ROOT = Path(__file__).resolve().parent.parent / "data"
_CONTRACT = Path("synthetic-dataset/contracts/auto-policy-synthetic.md")
_OUTPUT_NAMES = ("evidence-store.json", "decision.json", "run-metadata.json")
_IMAGE_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".webp"}


def _estimate_evidence(inputs):
    candidates = [item for item in inputs.attachments if item.path.suffix.lower() in (".txt", ".pdf")]
    attributes = {"check_type": "manifest_completeness", "exists": False}
    reason = "Aucun devis n’est référencé dans le manifeste."
    source_ref = f"{inputs.claim_ref}/attachments" if "attachments" in inputs.claim else inputs.claim_ref
    if len(candidates) > 1:
        attributes = {"check_type": "document_readability", "readable": False,
                      "candidates": [item.reference for item in candidates]}
        reason = "Plusieurs devis sont référencés sans désignation d’un devis principal."
    elif candidates:
        candidate = candidates[0]
        attributes = {"check_type": "file_presence", "expected_path": candidate.reference, "exists": False}
        reason = "Le devis référencé est introuvable."
        if candidate.exists:
            attributes.update(check_type="document_readability", exists=True, readable=False)
            try:
                if candidate.path.suffix.lower() != ".txt":
                    raise EstimateExtractionError("Seul le devis texte synthétique est pris en charge.")
                return parse_estimate(candidate.path.read_text(encoding="utf-8-sig"), candidate.reference)
            except (OSError, UnicodeError):
                reason = "Le devis référencé ne peut pas être lu comme texte UTF-8."
            except EstimateExtractionError as error:
                reason = str(error)
    return {
        "evidence_id": "ev-form-estimate-check",
        "source_type": "form",
        "source_ref": source_ref,
        "claim": reason,
        "confidence": 1.0,
        "attributes": attributes,
    }


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _export(output_dir, result, inventory, started, overwrite):
    published = []
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        if not overwrite and any(os.path.lexists(output_dir / name) for name in _OUTPUT_NAMES):
            raise DecisionPipelineError("export", "output_exists", "Un résultat existe déjà. Utiliser --overwrite pour le remplacer.")
        with TemporaryDirectory(prefix=".vericlaim-", dir=output_dir) as directory:
            staging = Path(directory)
            _write_json(staging / _OUTPUT_NAMES[0], result["evidence_store"])
            _write_json(staging / _OUTPUT_NAMES[1], result["decision"])
            _write_json(staging / _OUTPUT_NAMES[2], {
                "claim_id": result["decision"]["claim_id"],
                "total_seconds": perf_counter() - started,
                "images": inventory,
            })
            for name in _OUTPUT_NAMES:
                destination = output_dir / name
                if overwrite:
                    (staging / name).replace(destination)
                else:
                    # Exclusive creation preserves the no-overwrite guarantee without
                    # relying on hard-link support from the filesystem.
                    with destination.open("xb") as output:
                        published.append(destination)
                        output.write((staging / name).read_bytes())
    except (OSError, ValueError) as error:
        if isinstance(error, DecisionPipelineError):
            raise
        for path in published:
            path.unlink(missing_ok=True)
        code = "output_exists" if isinstance(error, FileExistsError) else "export_failed"
        raise DecisionPipelineError("export", code, str(error)) from error


def run_claim(
    claim_id: str, output_dir: Path, *, overwrite: bool = False, data_root: Path = _DATA_ROOT,
    use_rag: bool = False, rag_model: str | None = None,
) -> dict:
    """Validate, extract, analyze and export one dossier."""
    started = perf_counter()
    inputs = load_claim_input(data_root, claim_id)
    store = {
        "claim_id": inputs.claim["claim_id"],
        "domain": "auto",
        "evidences": [*extract_claim_evidence(inputs), _estimate_evidence(inputs)],
        "fraud": {"score": 0, "signals": []},
        "consistency": {"status": "ambiguous", "issues": ["analysis_pending"]},
    }
    try:
        _validate_schema(_STORE_VALIDATOR, store, "evidence_store_invalid")
    except DecisionValidationError as error:
        raise DecisionPipelineError("evidence_validation", error.code, error.message) from error
    try:
        clauses = load_clauses((data_root / _CONTRACT).resolve())
    except (OSError, UnicodeError, ContractFormatError) as error:
        raise DecisionPipelineError("contract_loading", "contract_unreadable", str(error)) from error
    # Keep the provenance stable across machines even when the CLI uses an absolute data root.
    contract_ref = f"{data_root.resolve().name}/{_CONTRACT.as_posix()}"
    clauses = tuple(replace(clause, source_ref=f"{contract_ref}#{clause.clause_id}") for clause in clauses)
    result = analyze_evidence(store, clauses)
    if use_rag:
        try:
            result["evidence_store"]["contract_rag"] = analyze_contract(
                result["evidence_store"], clauses, model=rag_model,
            )
            _validate_schema(_STORE_VALIDATOR, result["evidence_store"], "evidence_store_invalid")
        except ContractRAGError as error:
            raise DecisionPipelineError("contract_rag", error.code, error.message) from error
        except DecisionValidationError as error:
            raise DecisionPipelineError("contract_rag", error.code, error.message) from error
    inventory = [
        {"source_ref": attachment.reference, "exists": attachment.exists, "analyzed": False}
        for attachment in inputs.attachments
        if attachment.path.suffix.lower() in _IMAGE_SUFFIXES
    ]
    _export(Path(output_dir), result, inventory, started, overwrite)
    return result
