"""Connect extracted v1 evidence to the analysis modules and the final arbiter."""

from collections.abc import Sequence
from copy import deepcopy
import re

from .arbitration import arbitrate
from .contract_retrieval import Clause, clause_to_evidence, search_clauses
from .damage_consistency import assess_damage_consistency
from .decision_contract import DecisionValidationError, _STORE_VALIDATOR, _validate_schema
from .risk_assessment import RiskAssessmentError, _FORM, _ROLES, assess_risk


class DecisionPipelineError(ValueError):
    """Structured failure with a pipeline stage and the original error code."""

    def __init__(self, stage: str, code: str, message: str):
        self.stage = stage
        self.code = code
        self.message = message
        super().__init__(f"{stage} [{code}] {message}")


def _validate_inputs(store, clauses):
    _validate_schema(_STORE_VALIDATOR, store, "evidence_store_invalid")
    by_id = {}
    for evidence in store["evidences"]:
        evidence_id = evidence["evidence_id"]
        if evidence_id in by_id:
            raise DecisionValidationError("duplicate_evidence_id", f"Identifiant de preuve dupliqué : {evidence_id}.")
        if evidence_id in _ROLES and evidence["source_type"] != _ROLES[evidence_id][0]:
            raise DecisionValidationError("invalid_evidence_role", f"Type de source incompatible avec {evidence_id}.")
        by_id[evidence_id] = evidence

    if not isinstance(clauses, Sequence) or isinstance(clauses, (str, bytes, bytearray)):
        raise DecisionValidationError("invalid_contract_clauses", "Une séquence d’objets Clause est attendue.")
    seen = set()
    for clause in clauses:
        if (
            not isinstance(clause, Clause)
            or not isinstance(clause.clause_id, str)
            or not re.fullmatch(r"C-[0-9]+", clause.clause_id)
            or not all(isinstance(value, str) and value.strip() for value in (clause.title, clause.text, clause.source_ref))
        ):
            raise DecisionValidationError("invalid_contract_clauses", "Une clause fournie est mal formée.")
        if clause.clause_id in seen:
            raise DecisionValidationError("duplicate_clause_id", f"Identifiant de clause dupliqué : {clause.clause_id}.")
        seen.add(clause.clause_id)
    return by_id


def _clause_query(evidence_by_id):
    form = evidence_by_id.get(_FORM, {}).get("attributes", {})
    incident = form.get("incident")
    if not isinstance(incident, dict):
        incident = {}
    # These checks can apply even when the description is empty or vague.
    query = ["evidence requirement", "fraud review"]
    incident_type = incident.get("type")
    if incident_type == "collision":
        query.extend(("collision", "deductible"))
    elif incident_type == "mechanical_failure":
        query.append("mechanical failure")
    description = incident.get("description")
    if isinstance(description, str):
        query.append(description)
    return " ".join(query)


def _add_contract_evidence(store, clauses, evidence_by_id):
    matches = search_clauses(clauses, _clause_query(evidence_by_id)).matches
    selected = {match.clause.clause_id for match in matches}
    enriched = deepcopy(store)
    for clause in clauses:
        generated = clause_to_evidence(clause)
        evidence_id = generated["evidence_id"]
        existing = evidence_by_id.get(evidence_id)
        if existing is not None:
            # The v1 example predates the optional title from contract_retrieval.
            if "title" not in existing.get("attributes", {}):
                del generated["attributes"]["title"]
            if existing != generated:
                raise DecisionValidationError("contract_evidence_conflict", f"Contenu contractuel différent pour {evidence_id}.")
        elif clause.clause_id in selected:
            enriched["evidences"].append(generated)
    return enriched


def analyze_evidence(evidence_store: dict, contract_clauses: Sequence[Clause]) -> dict:
    """Return the enriched EvidenceStore and its decision without opening input files."""
    stage = "input_validation"
    try:
        evidence_by_id = _validate_inputs(evidence_store, contract_clauses)
        stage = "contract_retrieval"
        enriched = _add_contract_evidence(evidence_store, contract_clauses, evidence_by_id)
        stage = "risk_assessment"
        enriched = assess_risk(enriched)
        stage = "damage_consistency"
        enriched = assess_damage_consistency(enriched)
        stage = "output_validation"
        _validate_schema(_STORE_VALIDATOR, enriched, "evidence_store_invalid")
        stage = "arbitration"
        decision = arbitrate(enriched)
    except (DecisionValidationError, RiskAssessmentError) as error:
        raise DecisionPipelineError(stage, error.code, error.message) from error
    return {"evidence_store": enriched, "decision": decision}
