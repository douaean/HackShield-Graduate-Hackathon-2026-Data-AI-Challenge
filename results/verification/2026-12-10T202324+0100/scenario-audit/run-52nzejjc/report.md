# Audit « Et si… ? »

Trois scénarios contrôlés sur un dossier synthétique. Leur résultat renseigne ces propriétés locales.

| Scénario | Avant | Après | Statut | Explication |
| --- | --- | --- | --- | --- |
| devis-supprime | CLM-SYN-001 · covered / automatic · risque 0.0 · montant 1550 | CLM-SYN-001 · human_review / human_review · risque 0.0 · montant null | réussi | Toutes les propriétés du scénario sont vérifiées. |
| identifiant-change | CLM-SYN-001 · covered / automatic · risque 0.0 · montant 1550 | CLM-SYN-001-AUDIT · covered / automatic · risque 0.0 · montant 1550 | réussi | Toutes les propriétés du scénario sont vérifiées. |
| franchise-augmentee | CLM-SYN-001 · covered / automatic · risque 0.0 · montant 1550 | CLM-SYN-001 · covered / automatic · risque 0.0 · montant 1450 | réussi | Toutes les propriétés du scénario sont vérifiées. |

Bilan — 3 réussi, 0 échoué, 0 non applicable, 0 erreur technique.

Empreintes des entrées originales identiques — True.

## devis-supprime

- Modification — {"operation": "delete_file", "path": "sample-claim/repair-estimate.txt", "retained_attachment_reference": "../sample-claim/repair-estimate.txt"}
- Attendu — {"decision": "human_review", "route": "human_review", "eligible_amount_eur": null, "risk": "Aucun nouveau signal, score sans hausse.", "proof": "Contrôle de présence cité."}
- Écarts avant/après — {"claim_id": {"before": "CLM-SYN-001", "after": "CLM-SYN-001", "changed": false}, "decision": {"before": "covered", "after": "human_review", "changed": true}, "route": {"before": "automatic", "after": "human_review", "changed": true}, "fraud_score": {"before": 0.0, "after": 0.0, "changed": false}, "fraud_signals": {"before": [], "after": [], "changed": false}, "eligible_amount_eur": {"before": 1550, "after": null, "changed": true}}
- Preuve — ev-form-incident · data/synthetic-dataset/claims.json#/0 · citée True.
- Preuve — ev-form-estimate-check · data/synthetic-dataset/claims.json#/0/attachments · citée True.
- Preuve — ev-contract-c-03 · data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-03 · citée True.

## identifiant-change

- Modification — {"operation": "replace_field", "path": "synthetic-dataset/claims.json", "pointer": "/0/claim_id", "before": "CLM-SYN-001", "after": "CLM-SYN-001-AUDIT"}
- Attendu — {"claim_id": "CLM-SYN-001-AUDIT", "decision": "covered", "route": "automatic", "fraud_score": 0.0, "fraud_signals": [], "eligible_amount_eur": 1550}
- Écarts avant/après — {"claim_id": {"before": "CLM-SYN-001", "after": "CLM-SYN-001-AUDIT", "changed": true}, "decision": {"before": "covered", "after": "covered", "changed": false}, "route": {"before": "automatic", "after": "automatic", "changed": false}, "fraud_score": {"before": 0.0, "after": 0.0, "changed": false}, "fraud_signals": {"before": [], "after": [], "changed": false}, "eligible_amount_eur": {"before": 1550, "after": 1550, "changed": false}}
- Preuve — ev-form-incident · data/synthetic-dataset/claims.json#/0 · citée True.
- Preuve — ev-contract-policy · data/synthetic-dataset/policies.json#/0 · citée True.
- Preuve — ev-pdf-estimate · data/sample-claim/repair-estimate.txt · citée True.
- Preuve — ev-contract-c-01 · data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-01 · citée True.
- Preuve — ev-contract-c-03 · data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-03 · citée True.
- Preuve — ev-contract-c-05 · data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-05 · citée True.

## franchise-augmentee

- Modification — {"operation": "replace_field", "path": "synthetic-dataset/policies.json", "pointer": "/0/deductible_eur", "policy_id": "POL-SYN-AUTO-001", "before": 300, "after": 400}
- Attendu — {"decision": "covered", "route": "automatic", "fraud_score": 0.0, "fraud_signals": [], "eligible_amount_eur": 1450.0, "proof": "Police modifiée citée dans la raison du montant."}
- Écarts avant/après — {"claim_id": {"before": "CLM-SYN-001", "after": "CLM-SYN-001", "changed": false}, "decision": {"before": "covered", "after": "covered", "changed": false}, "route": {"before": "automatic", "after": "automatic", "changed": false}, "fraud_score": {"before": 0.0, "after": 0.0, "changed": false}, "fraud_signals": {"before": [], "after": [], "changed": false}, "eligible_amount_eur": {"before": 1550, "after": 1450, "changed": true}}
- Preuve — ev-contract-policy · data/synthetic-dataset/policies.json#/0 · citée True.
- Preuve — ev-pdf-estimate · data/sample-claim/repair-estimate.txt · citée True.
- Preuve — ev-contract-c-05 · data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-05 · citée True.
