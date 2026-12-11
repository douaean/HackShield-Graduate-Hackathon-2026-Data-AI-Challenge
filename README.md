# VeriClaim

VeriClaim est un prototype local de traitement de dossiers de sinistres automobiles synthétiques. Il valide un dossier, analyse un formulaire et un devis texte, conserve les résultats dans un EvidenceStore, recherche les clauses du contrat et produit une décision traçable avec des signaux de risque. Les dossiers incomplets ou ambigus peuvent être orientés vers une revue humaine.

Le projet vise le niveau intermédiaire recommandé du challenge. L'analyse des photos, le traitement général des PDF/OCR et de l'audio ne sont pas implémentés; les images fournies sont seulement inventoriées.

## Architecture

```text
Validation → extraction formulaire et devis texte
           → EvidenceStore → recherche lexicale des clauses
           → contrôles déterministes de risque et cohérence
           → arbitre → décision, citations et revue si nécessaire
```

L'arbitre reçoit l'EvidenceStore validé, pas les pièces brutes. Les citations de preuves doivent pointer vers des `evidence_id` existants. Le corrigé n'est utilisé que par l'évaluateur.

Le RAG contractuel est une option locale derrière `--rag`. Il utilise Ollama et explique les clauses retrouvées; il ne choisit pas la décision, la route, le score de risque ou le montant. La recherche actuelle est lexicale et déterministe. Voir [configuration et limites du RAG](docs/contract-rag.md).

## Installation sous Windows

La version de référence est Python 3.10. Depuis PowerShell à la racine du dépôt:

```powershell
py -3.10 -m venv .venv
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -m pip check
```

Si le lanceur `py` n'est pas disponible, utilisez l'exécutable de votre installation Python 3.10 pour créer `.venv`. Le parcours CLI et les données de démonstration fonctionnent localement sans clé API.

## Exécuter le prototype

```powershell
# Dossier complet
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/demo/CLM-SYN-001

# Dossier incomplet, qui doit passer en revue humaine
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-002 --output-dir results/demo/CLM-SYN-002

# Tests, évaluation des quatre cas et scénarios « Et si… ? »
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/evaluation
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/scenario-audit

# Performance locale sans RAG
& .\.venv\Scripts\python.exe -B -m vericlaim.performance --output-dir results/performance
```

Pour chaque dossier, le CLI écrit `evidence-store.json`, `decision.json` et `run-metadata.json`. Les commandes d'évaluation, d'audit et de performance créent chacune un nouveau dossier `run-*`. Choisissez un nouveau dossier de sortie pour un traitement individuel, ou utilisez `--overwrite` si vous souhaitez remplacer ses sorties.

### Lancer l'interface de démonstration

Installez les dépendances de l'interface séparément:

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt -c requirements-decision.txt
& .\.venv\Scripts\python.exe -B -m streamlit run ui/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Ouvrez `http://127.0.0.1:8501`. L'interface permet d'analyser un dossier, consulter les preuves citées et lancer l'audit de scénarios. Pour le parcours de démonstration, voir [docs/demo-ui.md](docs/demo-ui.md).

### Lancer le RAG local

Installez et démarrez Ollama, puis vérifiez que le modèle `qwen2.5:1.5b` est installé. Exemple:

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/rag-demo/CLM-SYN-001 --rag --model qwen2.5:1.5b
```

Les explications RAG sont protégées par des contrôles Python. Un statut `guarded` indique que ces contrôles ou replis ont été utilisés; ce statut ne garantit ni n'invalide à lui seul l'interprétation. Le dernier run des quatre dossiers sur la branche intégrée et ses limites sont détaillés dans [docs/RAG_NEXT_STEPS.md](docs/RAG_NEXT_STEPS.md).

## Évaluation et résultats consignés

Les rapports et protocoles sont dans:

- [Évaluation du système](docs/evaluation.md) — protocole, décisions, références, latence séparée du RAG et limites.
- [Vérification non-RAG](docs/non-rag-verification.md) — commandes et sorties de vérification du parcours lexical.
- [Mesure de performance](docs/performance.md) — échauffement, 20 passages mesurés par dossier, statistiques et environnement local.
- [Audit des exigences](docs/requirements-audit.md) — comparaison au brief du challenge.

Les anciens rapports indiquent 4/4 décisions, 4/4 routes, 50/50 références existantes et un cas perturbé correctement dirigé vers une revue humaine. Ces dossiers ont déjà servi au développement: ce ne sont pas des résultats d'évaluation indépendante. La mesure de performance est celle du chemin local sans Ollama. Les scores de fraude sont heuristiques et non calibrés; le taux de références mesure leur existence, pas le soutien sémantique de chaque conclusion.

Après résolution du conflit README pendant l'intégration locale, les 103 tests automatisés passent et `pip check` ne signale aucune dépendance cassée. Streamlit n'est pas installé dans cet environnement de travail, donc l'interface n'a pas été relancée ici. Pour la vérifier, installez les dépendances UI ci-dessus et suivez [le parcours de démonstration](docs/demo-ui.md). L'évaluation et l'audit enregistrés sur la branche du coéquipier sont des résultats historiques; relancez-les après toute modification du pipeline.

## Limites actuelles

- Les images sont inventoriées sans analyse; le devis de démonstration est lu comme texte UTF-8. L'OCR, les images et l'audio ne sont pas traités.
- La recherche de clauses est lexicale sur un petit contrat synthétique, pas une recherche vectorielle à grande échelle.
- Le score de risque utilise des règles heuristiques non calibrées. Il n'est ni une probabilité ni une preuve de fraude; précision, rappel et F1 ne sont pas établis, faute de labels de fraude fiables et d'un jeu indépendant.
- Un des dossiers synthétiques porte une étiquette attendue « risque faible » alors que ses données déclenchent des signaux de date et de montant et que la clause de revue demande une vérification. Signalez cette incohérence; ne présentez pas le score comme une validation de l'étiquette.
- Les quatre cas ont servi au développement. Ils ne démontrent pas la généralisation à des sinistres réels.
- Pour le RAG servi par Ollama en local, aucun frais d'API hébergée n'est attendu si aucun service externe n'est appelé. Les coûts d'électricité et de matériel ne sont pas mesurés. Quatre durées RAG sont consignées séparément, mais l'échantillon est trop petit pour un p95 fiable ou une comparaison contrôlée à froid/à chaud.
- L'interface est un prototype Streamlit; ce n'est pas un portail de gestion des sinistres en production.

## Documents du challenge

Lire le [brief](BRIEF.md), le [schéma EvidenceStore](contracts/evidence-store.schema.json), les [résultats attendus](RESULTS_EXPECTATIONS.md), la [checklist de rendu](SUBMISSION.md), le [guide de notation](EVALUATOR_GUIDE.md) et les [consignes de collaboration](COLLABORATION.md).

Les fichiers de démonstration sont synthétiques. Ne commitez aucune donnée personnelle réelle ni aucun secret. VehiDE est un jeu externe optionnel pour de futurs travaux d'analyse d'images; vérifier sa licence et les conditions de redistribution avant toute utilisation.

## Rapport de soumission

Le rapport public de SQUAD_XYZ présente la méthode, les résultats et les limites. [Rapport Markdown](docs/report-draft.md) · [Rapport PDF public](docs/VeriClaim_Report.pdf)
