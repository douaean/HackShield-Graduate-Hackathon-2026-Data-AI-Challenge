"""Apply the prototype decision rules to a finalized EvidenceStore."""

from decimal import Decimal, ROUND_HALF_UP, localcontext

from .damage_consistency import check_damage_consistency
from .decision_contract import DecisionValidationError, validate_decision
from .risk_assessment import (
    _ESTIMATE, _FORM, _ISSUE_CODES, _POLICY, _amount, _code, _date, _policy_id, assess_risk,
)


_MECHANICAL_ONLY = {
    "engine failure without a collision",
    "mechanical failure without a collision",
    "panne moteur sans collision",
    "panne mécanique sans collision",
}


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _string_set(value):
    if isinstance(value, list) and all(_text(item) for item in value):
        return set(value)
    return set()


def _incident(attributes):
    incident = attributes.get("incident")
    return incident if isinstance(incident, dict) else {}


def _clause_evidence(evidences):
    clauses = {}
    ambiguous = set()
    for evidence in evidences:
        attrs = evidence.get("attributes", {})
        clause_id = attrs.get("clause_id")
        if evidence["source_type"] != "contract" or not isinstance(clause_id, str):
            continue
        if clause_id in clauses:
            ambiguous.add(clause_id)
        clauses[clause_id] = evidence
    return {
        clause_id: evidence["evidence_id"]
        for clause_id, evidence in clauses.items()
        if clause_id not in ambiguous
        and _text(evidence["claim"])
        and evidence["claim"] == evidence["attributes"].get("text")
    }


def _eligible_amount(estimate, deductible):
    with localcontext() as context:
        # Keep the subtraction exact before rounding the result to cents.
        context.prec = max(estimate.adjusted(), deductible.adjusted(), 0) - min(
            estimate.as_tuple().exponent, deductible.as_tuple().exponent, -2
        ) + 3
        rounded = max(Decimal(0), estimate - deductible).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded == rounded.to_integral_value():
        return int(rounded)
    amount = float(rounded)
    if Decimal(str(amount)) != rounded:
        raise DecisionValidationError("amount_unrepresentable", "Le montant arrondi ne peut pas être représenté au centime.")
    return amount


class _Arbitration:
    def __init__(self, store):
        self.store = store
        self.evidence = {item["evidence_id"]: item for item in store["evidences"]}
        self.clauses = _clause_evidence(self.evidence.values())
        self.risk_reasons = []
        for signal in store["fraud"]["signals"]:
            body, references = signal.rsplit(" [", 1)
            code, explanation = body.split(" ", 1)
            self.risk_reasons.append(self.reason(code, explanation, references[:-1].split(", ")))

    def attributes(self, evidence_id, source_type):
        evidence = self.evidence.get(evidence_id, {})
        return evidence.get("attributes", {}) if evidence.get("source_type") == source_type else {}

    def reason(self, code, text, evidence_ids, clause_ids=()):
        ids = [evidence_id for evidence_id in evidence_ids if evidence_id in self.evidence]
        ids.extend(self.clauses[clause_id] for clause_id in clause_ids)
        if not ids:
            raise DecisionValidationError("no_citable_evidence", "Aucune preuve existante ne permet de justifier la décision.")
        return {"code": code, "text": text, "evidence_ids": list(dict.fromkeys(ids)), "clause_ids": list(clause_ids)}

    def finish(self, outcome, route, amount, reasons):
        reasons = reasons + self.risk_reasons
        citations = list(dict.fromkeys(evidence_id for reason in reasons for evidence_id in reason["evidence_ids"]))
        cap = 0.8 if route == "automatic" else 0.5
        decision = {
            "claim_id": self.store["claim_id"],
            "decision": outcome,
            "route": route,
            "fraud_score": self.store["fraud"]["score"],
            "fraud_signals": list(self.store["fraud"]["signals"]),
            "eligible_amount_eur": amount,
            "citations": citations,
            "confidence": min(cap, *(self.evidence[evidence_id]["confidence"] for evidence_id in citations)),
            "needs_human_review": route != "automatic",
            "explanation": " ".join(reason["text"] for reason in reasons),
            "reasons": reasons,
            "errors": [],
        }
        return validate_decision(decision, self.store)

    def review(self, code, text, evidence_ids, clause_ids=(), route="human_review"):
        return self.finish("human_review", route, None, [self.reason(code, text, evidence_ids, clause_ids)])

    def decide(self):
        form = self.attributes(_FORM, "form")
        policy = self.attributes(_POLICY, "contract")
        estimate = self.attributes(_ESTIMATE, "pdf")
        incident = _incident(form)
        incident_type = incident.get("type")
        description = incident.get("description")
        incident_date = _date(incident.get("date"))
        start = _date(policy.get("effective_from"))
        end = _date(policy.get("effective_to"))
        form_policy = _policy_id(form.get("policy_id"))
        loaded_policy = _policy_id(policy.get("policy_id"))
        foundation = [evidence_id for evidence_id in (_FORM, _POLICY) if evidence_id in self.evidence]
        if not foundation:
            foundation = list(self.evidence)[:1]
        c03 = ("C-03",) if "C-03" in self.clauses else ()

        if not all((form_policy, loaded_policy, incident_date, start, end)) or not (
            _text(incident_type) and _text(description)
        ):
            return self.review("essential_information", "Les preuves ne renseignent pas suffisamment l’incident ou la police.", foundation, c03)
        if form_policy != loaded_policy:
            return self.review("policy_mismatch", "La police déclarée diffère de la police associée au dossier.", foundation)
        if not start <= incident_date <= end:
            return self.review("policy_period", f"La date {incident_date} ne se situe pas dans une période valide établie par la police ({start} au {end}).", foundation)

        external_issues = any(_code(issue) not in _ISSUE_CODES for issue in self.store["consistency"]["issues"])
        conflicting_forms = [
            evidence_id for evidence_id, evidence in self.evidence.items()
            if evidence_id != _FORM and evidence["source_type"] == "form"
            and _text(other_type := _incident(evidence.get("attributes", {})).get("type"))
            and other_type != incident_type
        ]
        if conflicting_forms or (external_issues and incident_type == "mechanical_failure"):
            return self.review("unresolved_consistency", "Un écart de cohérence reste à examiner avant de statuer.", foundation + conflicting_forms, c03)

        if incident_type == "mechanical_failure":
            normalized = " ".join(description.casefold().strip().rstrip(".").split())
            if normalized not in _MECHANICAL_ONLY or incident.get("collision") is True:
                return self.review("exclusion_unproven", "La déclaration n’établit pas une panne mécanique sans collision selon les règles du prototype.", foundation)
            if "C-02" not in self.clauses:
                return self.review("clause_unavailable", "La clause C-02 est indisponible comme preuve exploitable.", foundation)
            reason = self.reason("mechanical_exclusion", "La déclaration identifie une panne mécanique sans collision, exclue par C-02 pour les dommages collision.", foundation, ("C-02",))
            return self.finish("not_covered", "automatic", 0, [reason])

        coverage = _string_set(policy.get("coverage"))
        if incident_type == "collision" and "collision_damage" not in coverage:
            return self.review("coverage_unestablished", "La garantie collision_damage ne peut pas être établie.", foundation)

        if self.risk_reasons:
            if "C-04" in self.clauses:
                reasons = [self.reason(
                    "material_contradiction",
                    "Les contradictions relevées justifient une revue spécialisée selon C-04.",
                    [_FORM, _ESTIMATE], ("C-04",),
                )]
                if incident_type == "collision" and "collision_damage" in coverage and "C-01" in self.clauses:
                    reasons.append(self.reason(
                        "collision_coverage_pending",
                        "C-01 conditionne la couverture à la période de validité de la police et à la "
                        "cohérence des dommages avec l’événement déclaré. "
                        f"La police inclut la garantie collision et la date déclarée ({incident_date}) "
                        f"se situe dans sa période de validité ({start} au {end}). "
                        "Les contradictions matérielles empêchent de conclure automatiquement à la couverture.",
                        foundation, ("C-01",),
                    ))
                return self.finish("human_review", "fraud_review", None, reasons)
            return self.review("clause_unavailable", "Une contradiction demande un examen humain. La clause C-04 est indisponible comme preuve exploitable.", [_FORM, _ESTIMATE])

        if external_issues:
            return self.review("unresolved_consistency", "Un écart de cohérence reste à examiner avant de statuer.", foundation, c03)

        if incident_type != "collision":
            return self.review("unsupported_incident", "Ce type d’incident nécessite un examen humain.", foundation)

        amount = _amount(estimate.get("amount_eur"))
        deductible = _amount(policy.get("deductible_eur"))
        if self.store["consistency"]["status"] != "consistent" or amount is None or deductible is None:
            checks = [
                evidence_id for evidence_id, evidence in self.evidence.items()
                if evidence["source_type"] == "form"
                and (
                    (evidence.get("attributes", {}).get("check_type") in ("file_presence", "manifest_completeness")
                     and evidence["attributes"].get("exists") is False)
                    or (evidence.get("attributes", {}).get("check_type") == "document_readability"
                        and evidence["attributes"].get("readable") is False)
                )
            ]
            return self.review("insufficient_evidence", "Les pièces ou les champs nécessaires au traitement de la collision sont insuffisants.", foundation + [_ESTIMATE] + checks, c03)

        damage_check = check_damage_consistency(self.store)
        if damage_check["status"] != "compatible":
            code = "damage_consistency_conflict" if damage_check["status"] == "contradictory" else "damage_consistency_unproven"
            return self.review(code, damage_check["reason"], damage_check["evidence_ids"] or foundation, c03)

        missing = [clause_id for clause_id in ("C-01", "C-03", "C-05") if clause_id not in self.clauses]
        if missing:
            return self.review("clause_unavailable", f"Clauses indisponibles comme preuves exploitables : {', '.join(missing)}.", foundation + [_ESTIMATE], c03)

        eligible = _eligible_amount(amount, deductible)
        return self.finish("covered", "automatic", eligible, [
            self.reason("collision_coverage", "La collision entre dans la période et la garantie de la police. " + damage_check["reason"], foundation + damage_check["evidence_ids"], ("C-01",)),
            self.reason("repair_evidence", "La description de l’incident et le devis documentent le dommage déclaré.", [_FORM, _ESTIMATE], ("C-03",)),
            self.reason("eligible_amount", f"Devis de {amount} EUR moins franchise de {deductible} EUR, avec un minimum de zéro et un arrondi au centime : {eligible} EUR.", [_ESTIMATE, _POLICY], ("C-05",)),
        ])


def arbitrate(evidence_store: dict) -> dict:
    """Verify the finalized risk checks in memory and return a validated v1 decision."""
    verified = assess_risk(evidence_store)
    if verified["fraud"] != evidence_store["fraud"] or any(
        verified["consistency"][field] != evidence_store["consistency"][field]
        for field in ("status", "issues")
    ):
        raise DecisionValidationError("risk_not_finalized", "Les résultats du risque ou de la cohérence sont en attente ou périmés.")
    return _Arbitration(evidence_store).decide()
