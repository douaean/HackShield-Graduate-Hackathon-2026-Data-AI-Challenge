"""Transcribe claim and policy fields independently."""

from ..input_validation import ClaimInput


def extract_claim_evidence(inputs: ClaimInput) -> list[dict]:
    return [
        {
            "evidence_id": "ev-form-incident",
            "source_type": "form",
            "source_ref": inputs.claim_ref,
            "claim": "Informations déclarées dans le formulaire de sinistre.",
            "confidence": 1.0,
            "attributes": {
                field: inputs.claim[field]
                for field in ("policy_id", "incident", "estimated_amount_eur", "reported_by")
                if field in inputs.claim
            },
        },
        {
            "evidence_id": "ev-contract-policy",
            "source_type": "contract",
            "source_ref": inputs.policy_ref,
            "claim": "Informations de la police associée par son identifiant.",
            "confidence": 1.0,
            "attributes": {
                field: inputs.policy[field]
                for field in ("policy_id", "product", "effective_from", "effective_to", "coverage", "deductible_eur")
                if field in inputs.policy
            },
        },
    ]
