"""Validate decision structure and references. Semantic support is a separate check."""

import json
import math
from pathlib import Path

from jsonschema import Draft202012Validator, validators


class DecisionValidationError(ValueError):
    """Validation failure with a machine-readable code and a readable message.

    evidence_store_invalid: EvidenceStore does not match the official schema.
    duplicate_evidence_id: An evidence ID appears more than once.
    decision_invalid: Decision fields do not match the decision schema.
    claim_id_mismatch: The decision belongs to a different claim.
    fraud_mismatch: The decision does not reproduce the stored score and signals.
    routing_invalid: Decision, route, review flag or amount are inconsistent.
    citation_invalid: References are missing, incomplete or incorrectly associated.
    """

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def _is_json_number(checker, value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


_JsonValidator = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine("number", _is_json_number),
)
_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "contracts" / "evidence-store.schema.json"
_STORE_VALIDATOR = _JsonValidator(json.loads(_SCHEMA_PATH.read_text(encoding="utf-8")))
_TEXT = {"type": "string", "pattern": r"\S"}
_STRINGS = {"type": "array", "items": {"type": "string"}}
_SCORE = {"type": "number", "minimum": 0, "maximum": 1}


def _object(properties):
    return {"type": "object", "properties": properties, "required": list(properties)}


_DECISION_VALIDATOR = _JsonValidator(_object({
    "claim_id": _TEXT,
    "decision": {"enum": ["covered", "not_covered", "human_review"]},
    "route": {"enum": ["automatic", "human_review", "fraud_review"]},
    "fraud_score": _SCORE,
    "fraud_signals": _STRINGS,
    "eligible_amount_eur": {"type": ["number", "null"], "minimum": 0},
    "citations": _STRINGS,
    "confidence": _SCORE,
    "needs_human_review": {"type": "boolean"},
    "explanation": _TEXT,
    "reasons": {"type": "array", "minItems": 1, "items": _object({
        "code": _TEXT, "text": _TEXT, "evidence_ids": _STRINGS, "clause_ids": _STRINGS,
    })},
    "errors": {"type": "array", "items": _object({
        "code": _TEXT, "message": _TEXT, "evidence_ids": _STRINGS,
    })},
}))


def _validate_schema(validator, value, code):
    error = next(validator.iter_errors(value), None)
    if error is not None:
        raise DecisionValidationError(code, f"{error.json_path}: {error.message}")


def _validate_routing(decision):
    outcome = decision["decision"]
    amount = decision["eligible_amount_eur"]
    review = decision["needs_human_review"]
    if decision["route"] == "automatic":
        valid = not review and (
            (outcome == "covered" and amount is not None)
            or (outcome == "not_covered" and amount == 0)
        )
    else:
        valid = review and outcome == "human_review" and amount is None
    if not valid:
        raise DecisionValidationError(
            "routing_invalid", "La décision, le routage, l'indicateur de revue et le montant sont incohérents."
        )


def _validate_references(decision, evidence_by_id):
    citations = set(decision["citations"])
    reason_ids = set()
    for reason in decision["reasons"]:
        if not reason["evidence_ids"]:
            raise DecisionValidationError("citation_invalid", "Chaque raison doit citer une preuve.")
        reason_ids.update(reason["evidence_ids"])

    references = citations | reason_ids
    for error in decision["errors"]:
        references.update(error["evidence_ids"])
    missing = references - evidence_by_id.keys()
    if missing:
        raise DecisionValidationError("citation_invalid", f"Preuves introuvables : {', '.join(sorted(missing))}.")
    if citations != reason_ids:
        raise DecisionValidationError("citation_invalid", "Les citations doivent correspondre aux preuves des raisons.")

    for reason in decision["reasons"]:
        cited_evidence = [evidence_by_id[evidence_id] for evidence_id in reason["evidence_ids"]]
        clause_ids = [
            evidence.get("attributes", {}).get("clause_id")
            for evidence in cited_evidence
            if evidence["source_type"] == "contract"
        ]
        for clause_id in reason["clause_ids"]:
            if clause_id not in clause_ids:
                raise DecisionValidationError(
                    "citation_invalid", f"La raison {reason['code']} ne cite aucune preuve contractuelle pour {clause_id!r}."
                )


def validate_decision(decision: dict, evidence_store: dict) -> dict:
    """Return the original decision after checking it against the supplied EvidenceStore."""
    _validate_schema(_STORE_VALIDATOR, evidence_store, "evidence_store_invalid")
    evidence_by_id = {}
    for evidence in evidence_store["evidences"]:
        evidence_id = evidence["evidence_id"]
        if evidence_id in evidence_by_id:
            raise DecisionValidationError("duplicate_evidence_id", f"Identifiant de preuve dupliqué : {evidence_id}.")
        evidence_by_id[evidence_id] = evidence

    _validate_schema(_DECISION_VALIDATOR, decision, "decision_invalid")
    if decision["claim_id"] != evidence_store["claim_id"]:
        raise DecisionValidationError("claim_id_mismatch", "Les identifiants de dossier diffèrent.")
    fraud = evidence_store["fraud"]
    if decision["fraud_score"] != fraud["score"] or decision["fraud_signals"] != fraud["signals"]:
        raise DecisionValidationError("fraud_mismatch", "Le score ou les signaux de fraude diffèrent de l'EvidenceStore.")
    _validate_routing(decision)
    _validate_references(decision, evidence_by_id)
    return decision
