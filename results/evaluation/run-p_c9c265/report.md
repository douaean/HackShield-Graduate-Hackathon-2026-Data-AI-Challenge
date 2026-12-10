# Évaluation VeriClaim

Ces quatre dossiers ont déjà servi au développement. Les mesures décrivent ces exécutions et ne constituent pas une évaluation indépendante.

| Dossier | Décision attendue / observée | Route attendue / observée | Montant attendu / observé (€) | Risque attendu / score observé | Clauses attendues / citées | Références existantes / émises | Durée (ms) | Critères comparés |
| --- | --- | --- | --- | ---: | --- | ---: | ---: | --- |
| CLM-SYN-001 | covered / covered | automatic / automatic | non défini / 1550 | low / 0.0 (non évaluée) | C-01, C-05 / C-01, C-03, C-05 | 16/16 | 18.87 | Réussite |
| CLM-SYN-002 | human_review / human_review | human_review / human_review | non défini / null | unknown / 0.0 (non évaluée) | C-03 / C-03 | 8/8 | 16.89 | Réussite |
| CLM-SYN-003 | human_review / human_review | fraud_review / fraud_review | non défini / null | high / 0.8 (non évaluée) | C-01, C-04 / C-01, C-04 | 15/15 | 17.39 | Réussite |
| CLM-SYN-004 | not_covered / not_covered | automatic / automatic | non défini / 0 | low / 0.8 (non évaluée) | C-02 / C-02 | 11/11 | 18.44 | Réussite |

## Mesures

- Décisions correctes — 4/4 (100.0%).
- Routages corrects — 4/4 (100.0%).
- Dossiers en revue humaine ou spécialisée — 2/4 (50.0%).
- Références existantes — 50/50 (100.0%).
- Dossiers satisfaisant tous les critères comparés — 4/4 (100.0%).
- Échecs techniques — 0/4.
- Comparaisons qualitatives du risque non évaluées — 4. Aucun seuil qualitatif prédéfini. Ces comparaisons sont exclues des critères de réussite.
- Latence moyenne — 17.89 ms sur 4 tentatives, export compris.

Le comptage porte sur les occurrences structurées de références dans la décision. L’existence des preuves et leur soutien réel aux affirmations sont deux contrôles distincts. Ce rapport mesure l’existence. Il ne calcule aucune précision, aucun rappel ni F1 de fraude.

## Signaux de risque observés

- CLM-SYN-003 — ESTIMATE_BEFORE_INCIDENT Devis du 2026-11-18, 7 jour(s) avant l’incident du 2026-11-25. [ev-form-incident, ev-pdf-estimate] MATERIAL_AMOUNT_MISMATCH Déclaré 9800 EUR, devis 1850 EUR. Écart 7950 EUR, supérieur à 500 EUR et à 20 % du devis (370.00 EUR). [ev-form-incident, ev-pdf-estimate]
- CLM-SYN-004 — ESTIMATE_BEFORE_INCIDENT Devis du 2026-11-18, 10 jour(s) avant l’incident du 2026-11-28. [ev-form-incident, ev-pdf-estimate] MATERIAL_AMOUNT_MISMATCH Déclaré 3100 EUR, devis 1850 EUR. Écart 1250 EUR, supérieur à 500 EUR et à 20 % du devis (370.00 EUR). [ev-form-incident, ev-pdf-estimate]

## Perturbation · devis référencé supprimé

- Résultat — réussite. Devis manquant cité en revue humaine, risque inchangé.
- Dossier — CLM-SYN-001. Décision human_review, route human_review, montant null.
- Score de risque avant et après — 0.0 puis 0.0.
- Latence — 20.22 ms.
- Citations — ev-form-incident, ev-contract-policy, ev-form-estimate-check, ev-contract-c-03.
