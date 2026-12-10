"""Assess date and amount contradictions using only EvidenceStore v1."""

from copy import deepcopy
from datetime import date
from decimal import Decimal
from math import isfinite

from .decision_contract import _STORE_VALIDATOR, _validate_schema


_FORM = "ev-form-incident"
_ESTIMATE = "ev-pdf-estimate"
_POLICY = "ev-contract-policy"
_ROLES = {
    _FORM: ("form", "formulaire d’incident"),
    _ESTIMATE: ("pdf", "devis"),
    _POLICY: ("contract", "police"),
}
_WEIGHTS = {"ESTIMATE_BEFORE_INCIDENT": 0.5, "MATERIAL_AMOUNT_MISMATCH": 0.3}
_ISSUE_CODES = {
    *_WEIGHTS, "RISK_EVIDENCE_MISSING", "RISK_SOURCE_TYPE_INVALID",
    "RISK_FIELD_INVALID", "RISK_ZERO_ESTIMATE", "RISK_POLICY_ID_MISMATCH",
}


class RiskAssessmentError(ValueError):
    """A duplicate evidence ID or a conflicting fraud assessment."""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def _code(entry):
    return entry.split(maxsplit=1)[0] if entry.strip() else ""


def _score(codes):
    return min(1.0, sum((_WEIGHTS[code] for code in dict.fromkeys(codes)), 0.0))


def _entry(code, message, *evidence_ids):
    citations = f" [{', '.join(evidence_ids)}]" if evidence_ids else ""
    return f"{code} {message}{citations}"


def _date(value):
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return None
        if parsed.isoformat() == value:
            return parsed
    return None


def _amount(value):
    if type(value) is float and not isfinite(value):
        return None
    if type(value) in (int, float) and value >= 0:
        return Decimal(str(value))
    return None


def _policy_id(value):
    return value if isinstance(value, str) and value.strip() else None


def _field(attributes, evidence_id, path, parse, issues):
    if evidence_id not in attributes:
        return None
    value = attributes[evidence_id]
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    parsed = parse(value)
    if parsed is None:
        issues.append(_entry("RISK_FIELD_INVALID", f"attributes.{path} absent ou invalide.", evidence_id))
    return parsed


def assess_risk(evidence_store: dict) -> dict:
    """Return a deep copy with the risk score and consistency checks recomputed."""
    _validate_schema(_STORE_VALIDATOR, evidence_store, "evidence_store_invalid")
    evidence_by_id = {}
    for evidence in evidence_store["evidences"]:
        evidence_id = evidence["evidence_id"]
        if evidence_id in evidence_by_id:
            raise RiskAssessmentError("duplicate_evidence_id", f"Identifiant de preuve dupliqué : {evidence_id}.")
        evidence_by_id[evidence_id] = evidence

    fraud = evidence_store["fraud"]
    prior_codes = [_code(signal) for signal in fraud["signals"]]
    if any(code not in _WEIGHTS for code in prior_codes) or fraud["score"] != _score(prior_codes):
        raise RiskAssessmentError("fraud_conflict", "Le bloc fraude contient un résultat d’un autre producteur ou un score incompatible.")

    issues = []
    signals = []
    attributes = {}
    for evidence_id, (source_type, role) in _ROLES.items():
        evidence = evidence_by_id.get(evidence_id)
        if evidence is None:
            issues.append(_entry("RISK_EVIDENCE_MISSING", f"Preuve requise absente pour le rôle {role}."))
        elif evidence["source_type"] != source_type:
            issues.append(_entry("RISK_SOURCE_TYPE_INVALID", f"Type {source_type} attendu pour le rôle {role}.", evidence_id))
        else:
            attributes[evidence_id] = evidence.get("attributes", {})

    incident_date = _field(attributes, _FORM, "incident.date", _date, issues)
    estimate_date = _field(attributes, _ESTIMATE, "estimate_date", _date, issues)
    if incident_date is not None and estimate_date is not None and estimate_date < incident_date:
        days = (incident_date - estimate_date).days
        signals.append(_entry(
            "ESTIMATE_BEFORE_INCIDENT",
            f"Devis du {estimate_date}, {days} jour(s) avant l’incident du {incident_date}.",
            _FORM, _ESTIMATE,
        ))

    declared = _field(attributes, _FORM, "estimated_amount_eur", _amount, issues)
    estimate = _field(attributes, _ESTIMATE, "amount_eur", _amount, issues)
    if estimate == 0:
        issues.append(_entry("RISK_ZERO_ESTIMATE", "Devis de 0 EUR, écart relatif à examiner.", _ESTIMATE))
    elif declared is not None and estimate is not None:
        difference = abs(declared - estimate)
        relative_threshold = estimate * Decimal("0.20")
        if difference > 500 and difference > relative_threshold:
            signals.append(_entry(
                "MATERIAL_AMOUNT_MISMATCH",
                f"Déclaré {declared} EUR, devis {estimate} EUR. Écart {difference} EUR, "
                f"supérieur à 500 EUR et à 20 % du devis ({relative_threshold} EUR).",
                _FORM, _ESTIMATE,
            ))

    declared_policy = _field(attributes, _FORM, "policy_id", _policy_id, issues)
    loaded_policy = _field(attributes, _POLICY, "policy_id", _policy_id, issues)
    if declared_policy is not None and loaded_policy is not None and declared_policy != loaded_policy:
        issues.append(_entry("RISK_POLICY_ID_MISMATCH", "La police déclarée diffère de la police chargée.", _FORM, _POLICY))

    enriched = deepcopy(evidence_store)
    consistency = enriched["consistency"]
    preserved = [
        issue for issue in consistency["issues"]
        if issue != "analysis_pending" and _code(issue) not in _ISSUE_CODES
    ]
    consistency["issues"] = preserved + issues + signals
    consistency["status"] = "inconsistent" if signals else "ambiguous" if issues else "consistent"
    enriched["fraud"].update(score=_score(_code(signal) for signal in signals), signals=signals)
    _validate_schema(_STORE_VALIDATOR, enriched, "evidence_store_invalid")
    return enriched
