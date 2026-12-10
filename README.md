# VeriClaim

VeriClaim aide à trier les dossiers de sinistre automobile et à expliquer les décisions. Le prototype traite deux types d’informations, le formulaire et le devis texte, avec la police et le contrat synthétiques associés. Il produit une décision avec des preuves citées, un montant admissible quand il peut être calculé et des signaux de risque expliqués. Un dossier incomplet ou contradictoire peut être orienté vers une revue humaine ou une revue fraude.

## Fonctionnement

```text
Validation → extraction du formulaire, de la police et du devis texte
           → EvidenceStore → recherche des clauses
           → contrôles de risque et de cohérence
           → arbitre → décision ou revue humaine
```

L’orchestration est pilotée par le code Python. L’arbitre reçoit uniquement l’EvidenceStore validé. Il se fonde sur les preuves déjà enregistrées, y compris les clauses, et la sortie est validée avant export. Les pièces brutes sont lues en amont. Les citations utilisent des `evidence_id` existants. Le corrigé sert uniquement à l’évaluation. [Architecture](ARCHITECTURE.md) · [Schéma officiel](contracts/evidence-store.schema.json) · [Conventions v1](proposals/formats/README.md) · [Raccordement technique](docs/decision-handoff.md)

## Installation sous Windows avec PowerShell

Récupérez le dépôt et ouvrez PowerShell à sa racine. La version vérifiée est **Python 3.10.0**. Avec le lanceur Windows Python, créez l’environnement puis utilisez directement son exécutable. Le parcours actuel fonctionne localement sans clé API ni service externe.

```powershell
py -3.10 -m venv .venv
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -m pip check
```

Si le lanceur `py` est indisponible, utilisez l’exécutable de votre installation Python 3.10 pour la première commande, avec les arguments `-m venv .venv`. Les données nécessaires à la démonstration sont incluses. [Dépendances](requirements-decision.txt) · [Jeu synthétique](data/synthetic-dataset/README.md)

## Exécuter le prototype

Depuis la racine du dépôt.

```powershell
# Tests
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v

# Dossier complet, puis dossier sans devis
$demoDir = "results/demo-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')"
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir "$demoDir/CLM-SYN-001"
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-002 --output-dir "$demoDir/CLM-SYN-002"

# Évaluation des quatre dossiers et d’un cas perturbé
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/evaluation

# Audit « Et si… ? »
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/scenario-audit

# Mesure de performance
& .\.venv\Scripts\python.exe -B -m vericlaim.performance --output-dir results/performance
```

| Commande | Fichiers produits |
| --- | --- |
| Traitement d’un dossier | `evidence-store.json`, `decision.json` et `run-metadata.json`, qui contient la durée et l’inventaire des images. |
| Évaluation | `summary.json`, `cases.csv`, `report.md` et sorties individuelles, y compris le cas perturbé. |
| Audit | `audit.json`, `report.md`, entrées de reproduction et manifestes des changements, décisions et EvidenceStores de la référence et des variantes exécutées. |
| Performance | `attempts.csv` pour les tentatives brutes et `summary.json` pour les statistiques et la stabilité observée. |

Pour un traitement individuel, `output_exists` signale qu’un fichier de sortie existe déjà. Pour conserver les résultats, choisissez un autre dossier. **`--overwrite` remplace les fichiers de sortie existants du traitement individuel** dans le dossier choisi. L’évaluation, l’audit et la mesure de performance créent chacun un nouveau sous-dossier `run-*` à chaque appel. Les erreurs bloquantes du traitement individuel sont renvoyées en JSON avec `stage`, `code` et `message`.

## Résultats vérifiés

- **98 tests réussis** à la dernière vérification. [Compte rendu de performance et de tests](docs/performance.md)
- **4/4 décisions et 4/4 routages conformes**, **50/50 occurrences de références existantes** et aucun échec technique sur le jeu de développement. Le dossier complet donne **1 550 €**. Le dossier sans devis passe en revue humaine avec un montant `null`. [Rapport d’évaluation](results/verification/2026-12-10T202324+0100/evaluation/run-vt32zbax/report.md) · [Vérification du parcours](docs/non-rag-verification.md)
- **3 scénarios d’audit réussis**. Le devis supprimé déclenche une revue humaine sans hausse du risque. Le nouvel identifiant conserve la décision, et la hausse de franchise de 100 € ramène le montant à **1 450 €**. [Rapport d’audit](results/verification/2026-12-10T202324+0100/scenario-audit/run-52nzejjc/report.md)

La mesure locale sans RAG compte un échauffement puis 20 passages mesurés par dossier. Les 80 passages ont réussi. Les durées ci-dessous incluent l’export. [Protocole](docs/performance.md) · [Mesures brutes](results/performance/run-zsax5_n9/attempts.csv) · [Synthèse](results/performance/run-zsax5_n9/summary.json)

| Dossier | Moyenne (ms) | Médiane (ms) | p95 (ms) |
| --- | ---: | ---: | ---: |
| CLM-SYN-001 | 16,87 | 16,92 | 19,67 |
| CLM-SYN-002 | 16,23 | 15,98 | 18,98 |
| CLM-SYN-003 | 19,92 | 19,03 | 25,40 |
| CLM-SYN-004 | 17,54 | 16,15 | 20,81 |

## Limites

- Les images sont inventoriées sans analyse. Le devis de démonstration est un fichier texte UTF-8. L’OCR et la lecture générale de PDF restent hors périmètre.
- La recherche des clauses est lexicale et déterministe. Le risque repose sur des règles heuristiques non calibrées. Le score ne s’interprète pas comme une probabilité de fraude, et les étiquettes qualitatives du corrigé restent non évaluées.
- Le taux de références vérifie que les preuves existent dans l’EvidenceStore. Il ne mesure pas la pertinence de chaque citation ni son soutien réel à l’affirmation.
- Les quatre cas ont déjà servi au développement. Leurs répétitions ne constituent pas de nouveaux dossiers indépendants.
- Les latences publiées concernent le parcours local sans RAG. Les coûts matériels et énergétiques n’ont pas été mesurés.

## RAG, livraison et documents officiels

Cette branche contient la recherche lexicale locale du contrat synthétique et une première interface Streamlit pour consulter les preuves et lancer l’audit. L’intégration du RAG/Ollama développé séparément par Saad reste à vérifier. Le rapport PDF, la démonstration finale et l’intégration dans la branche de livraison de l’équipe restent à terminer. [Installation et lancement de l’interface](docs/demo-ui.md)

Le hackathon demande un parcours traçable, un cas normal et un cas ambigu ou suspect à démontrer, et une présentation de 5 à 8 minutes. Confirmez le nom exact de la branche de livraison de l’équipe dans le fork. [Sujet](BRIEF.md) · [Checklist de soumission](SUBMISSION.md) · [Grille d’évaluation](EVALUATION.md) · [Résultats attendus](RESULTS_EXPECTATIONS.md) · [Guide de notation](EVALUATOR_GUIDE.md)

Les fichiers de démonstration sont synthétiques. Les secrets et données personnelles restent hors du dépôt. VehiDE reste un jeu externe optionnel pour un travail futur sur les images. Vérifiez les conditions de licence et de redistribution avant d’utiliser un jeu externe. [Guide des données](DATASETS.md) · [Instructions VehiDE](data/vehide/README.md)
