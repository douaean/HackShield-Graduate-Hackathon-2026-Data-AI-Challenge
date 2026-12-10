# Vérification du parcours lexical de VeriClaim

> **Instantané historique :** cette vérification a été exécutée sur `mustapha/non-rag-finalization` au commit `4af8de6`, avant l'intégration dans `BRANCH_SQUAD_XYZ`. Les résultats ci-dessous décrivent ce commit. La vérification post-intégration enregistrée sur `BRANCH_SQUAD_XYZ` (`98a0388`) compte 103 tests réussis; voir `docs/requirements-audit.md`. Les commandes d'évaluation et d'audit ci-dessous restent des résultats du commit historique, sauf si elles sont relancées sur la branche actuelle.

- Début de la vérification le 10 décembre 2026 à 20:23:24 (UTC+01:00, Africa/Casablanca).
- Branche `mustapha/non-rag-finalization`, commit `4af8de6d5427eb12597f545820c0d0587f1691fe`.
- Microsoft Windows NT 10.0.26300.0, Python 3.10.0 dans `.venv`.
- Vérification précédente sur ce commit — `pip check` a répondu `No broken requirements found.` et les 96 tests ont réussi. Les commandes ci-dessous ont réutilisé cet environnement et le code du commit.

## Commandes exécutées

Depuis la racine du dépôt, dans un nouveau dossier de résultats.

```powershell
& .\.venv\Scripts\python.exe --version
$verificationDir = 'results/verification/2026-12-10T202324+0100'
New-Item -ItemType Directory -Path $verificationDir -ErrorAction Stop | Out-Null
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir "$verificationDir/run-1/CLM-SYN-001"
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-002 --output-dir "$verificationDir/run-1/CLM-SYN-002"
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir "$verificationDir/evaluation"
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir "$verificationDir/scenario-audit"
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir "$verificationDir/run-2/CLM-SYN-001"
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-002 --output-dir "$verificationDir/run-2/CLM-SYN-002"
```

Les six exécutions ont retourné le code 0. La comparaison a été exécutée avec le Python de `.venv` et `-B`, par lecture des quatre `decision.json` exportés. Aucun modèle externe n’a été lancé. Le corrigé a servi uniquement dans l’évaluateur. La sortie console capturée de l’évaluateur affichait des accents mal décodés. Les fichiers du run ont été lus en UTF-8.

## Décisions observées

| Dossier | Décision | Route | Montant admissible | Score | Citations |
| --- | --- | --- | ---: | ---: | --- |
| CLM-SYN-001 | `covered` | `automatic` | 1 550 € | 0,0 | `ev-form-incident`, `ev-contract-policy`, `ev-pdf-estimate`, `ev-contract-c-01`, `ev-contract-c-03`, `ev-contract-c-05` |
| CLM-SYN-002 | `human_review` | `human_review` | `null` | 0,0 | `ev-form-incident`, `ev-contract-policy`, `ev-form-estimate-check`, `ev-contract-c-03` |
| CLM-SYN-003 (évaluation) | `human_review` | `fraud_review` | `null` | 0,8 | `ev-form-incident`, `ev-pdf-estimate`, `ev-contract-c-04`, `ev-contract-policy`, `ev-contract-c-01` |
| CLM-SYN-004 (évaluation) | `not_covered` | `automatic` | 0 € | 0,8 | `ev-form-incident`, `ev-contract-policy`, `ev-contract-c-02`, `ev-pdf-estimate` |

Pour chacun des dossiers 001 et 002, les deux passages ont donné les mêmes décision, route, montant, score et signaux. Les signaux étaient vides dans les deux passages des deux dossiers. La durée et les chemins ont été exclus de la comparaison. Ce contrôle porte sur deux exécutions par dossier et ne démontre pas une stabilité générale.

Décisions du [premier passage, dossier 001](../results/verification/2026-12-10T202324+0100/run-1/CLM-SYN-001/decision.json) et [dossier 002](../results/verification/2026-12-10T202324+0100/run-1/CLM-SYN-002/decision.json). Décisions du [second passage, dossier 001](../results/verification/2026-12-10T202324+0100/run-2/CLM-SYN-001/decision.json) et [dossier 002](../results/verification/2026-12-10T202324+0100/run-2/CLM-SYN-002/decision.json). Chaque dossier contient aussi l’EvidenceStore et les métadonnées.

## Évaluation et audit

- Évaluation — 4/4 décisions et 4/4 routages corrects, 4/4 dossiers satisfaisant les critères comparés, 2/4 orientés vers un humain, 50/50 références existantes et 0 échec technique. Latence moyenne de 18,81 ms, export compris. Dans le cas perturbé séparé, la suppression du devis entraîne une revue humaine, un montant `null` et un score inchangé à 0,0. [Rapport](../results/verification/2026-12-10T202324+0100/evaluation/run-vt32zbax/report.md) · [Synthèse JSON](../results/verification/2026-12-10T202324+0100/evaluation/run-vt32zbax/summary.json)
- Audit « Et si… ? » — 3 réussites, 0 échec, 0 cas non applicable, 0 erreur technique. Le devis supprimé entraîne une revue humaine sans nouveau signal. Le nouvel identifiant laisse les champs métier comparés identiques. La hausse de franchise maintient la couverture automatique et ramène le montant à 1 450 €. Les empreintes SHA-256 des entrées originales concordent. [Rapport](../results/verification/2026-12-10T202324+0100/scenario-audit/run-52nzejjc/report.md) · [Audit JSON](../results/verification/2026-12-10T202324+0100/scenario-audit/run-52nzejjc/audit.json)

## Limites

Les quatre dossiers ont déjà servi au développement. Le risque qualitatif reste non évalué et le score n’est pas calibré. La vérification des références établit que les preuves existent dans le store. Le soutien réel des affirmations n’est pas mesuré. Les images ne sont pas analysées. L’extraction porte sur un devis texte, sans traitement PDF ni OCR. La recherche de clauses est lexicale. Aucun p95 n’a été calculé.
