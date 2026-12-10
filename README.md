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

Pour exécuter l'analyse contractuelle RAG locale avec Ollama, voir [docs/contract-rag.md](docs/contract-rag.md).
Pour l'état du projet face aux exigences du challenge, voir [docs/requirements-audit.md](docs/requirements-audit.md).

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

# Analyse RAG (nécessite Ollama local)
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --rag --output-dir results/rag-demo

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

- **98 tests réussis** à la dernière vérification (parcours déterministe). [Compte rendu de performance et de tests](docs/performance.md)
- **4/4 décisions et 4/4 routages conformes**, **50/50 occurrences de références existantes** et aucun échec technique sur le jeu de développement. Le dossier complet donne **1 550 €**. Le dossier sans devis passe en revue humaine avec un montant `null`. [Rapport d’évaluation](results/verification/2026-12-10T202324+0100/evaluation/run-vt32zbax/report.md) · [Vérification du parcours](docs/non-rag-verification.md)
- **3 scénarios d’audit réussis**. Le devis supprimé déclenche une revue humaine sans hausse du risque. Le nouvel identifiant conserve la décision, et la hausse de franchise de 100 € ramène le montant à **1 450 €**. [Rapport d’audit](results/verification/2026-12-10T202324+0100/scenario-audit/run-52nzejjc/report.md)

## Limites

- Les images sont inventoriées sans analyse visuelle.
- La recherche des clauses déterministe est complétée par une analyse RAG probabiliste (Ollama) qui nécessite une vérification humaine pour les cas ambigus.
- Les latences publiées concernent le parcours local sans RAG. Le RAG ajoute une latence significative dépendant du matériel.

## RAG, livraison et documents officiels

L’intégration du RAG/Ollama permet une analyse textuelle approfondie des clauses. Le rapport PDF, la démonstration finale et l’intégration dans la branche de livraison de l’équipe restent à terminer. [Installation et lancement de l’interface](docs/demo-ui.md)

Le hackathon demande un parcours traçable, un cas normal et un cas ambigu ou suspect à démontrer. [Sujet](BRIEF.md) · [Checklist de soumission](SUBMISSION.md) · [Grille d’évaluation](EVALUATION.md) · [Résultats attendus](RESULTS_EXPECTATIONS.md) · [Guide de notation](EVALUATOR_GUIDE.md)
