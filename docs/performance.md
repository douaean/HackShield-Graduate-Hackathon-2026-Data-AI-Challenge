# Performance du parcours lexical VeriClaim

> **Portée de cette mesure :** le benchmark ci-dessous est un instantané du commit `4af8de6` sur `mustapha/non-rag-finalization`, avant l'intégration dans `BRANCH_SQUAD_XYZ`. Il mesure le parcours sans RAG de ce commit seulement. Après intégration, la suite compte 103 tests sur `BRANCH_SQUAD_XYZ` (`98a0388`), mais le benchmark de performance n'a pas été relancé sur ce commit. Ne présentez donc pas ces latences comme une mesure fraîche du commit d'intégration.

Mesure effectuée le 10 décembre 2026 à 20:44 (UTC+01:00, Africa/Casablanca), sur `mustapha/non-rag-finalization` à partir de `4af8de6`. Windows AMD64, version 10.0.26300, et Python 3.10.0 dans `.venv`. La machine dispose d’un Intel Core i7-8750H à 2,20 GHz (12 processeurs logiques), de 15,88 Gio de RAM visibles, dont 2,40 Gio disponibles peu avant le run, et d’une GeForce GTX 1050 de 4 Gio. Le parcours mesuré utilise le CPU.

## Reproduction

Depuis la racine du dépôt sous PowerShell.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests
& .\.venv\Scripts\python.exe -B -m vericlaim.performance --output-dir results/performance
```

L’outil lit le manifeste des dossiers, lance un échauffement par dossier puis 20 passages mesurés par dossier, séquentiellement et dans l’ordre du manifeste. Chaque appel à `run_claim` utilise un dossier temporaire distinct. Les exports temporaires sont nettoyés après chaque appel. Un nouveau dossier de run conserve le CSV et le JSON à chaque exécution.

`perf_counter` démarre juste avant l’appel à `run_claim` et s’arrête à son retour ou à son exception. La durée inclut la lecture et la validation des entrées, l’extraction, le chargement et la recherche lexicale des clauses, le risque, la cohérence, la décision, la sérialisation et la publication des trois fichiers d’export. Elle exclut le démarrage de Python, la création et le nettoyage du dossier temporaire de la tentative et l’écriture des fichiers de mesures.

Chaque ligne du CSV correspond à une tentative, avec sa phase, son statut et sa durée. Les erreurs restent comptabilisées avec leur type, leur étape et leur code. Le JSON donne des statistiques distinctes par phase et par statut. Les statistiques d’un groupe vide valent `null`. Le p95 est le rang entier supérieur **ceil(0,95 × n)** dans les durées triées, avec des rangs commençant à 1. Pour 20 réussites, c’est la 19e valeur. La moyenne est arithmétique et la médiane prend la moyenne des deux valeurs centrales si l’effectif est pair.

## Résultats observés

98 tests réussis. Les quatre échauffements ont réussi. Les 80 passages mesurés ont aussi réussi, sans erreur technique.

| Dossier | Échauffement (ms) | Mesurés / réussis / erreurs | Moyenne (ms) | Médiane (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLM-SYN-001 | 16,66 | 20 / 20 / 0 | 16,87 | 16,92 | 19,67 |
| CLM-SYN-002 | 13,65 | 20 / 20 / 0 | 16,23 | 15,98 | 18,98 |
| CLM-SYN-003 | 17,17 | 20 / 20 / 0 | 19,92 | 19,03 | 25,40 |
| CLM-SYN-004 | 15,48 | 20 / 20 / 0 | 17,54 | 16,15 | 20,81 |

Pour chacun des dossiers, les 21 sorties réussies ont donné les mêmes décision, route, montant, score et liste de signaux. Le décompte inclut l’échauffement pour la stabilité et l’exclut des latences mesurées. [Mesures brutes](../results/performance/run-zsax5_n9/attempts.csv) · [Synthèse JSON](../results/performance/run-zsax5_n9/summary.json)

## Coûts et limites

La lecture du chemin d’exécution montre des accès aux fichiers locaux et aucun client d’API ou appel de modèle. Un contrôle séparé des quatre dossiers avec un crochet d’audit Python a relevé zéro événement `socket.*`. Le parcours ne génère pas de frais d’API. Il mobilise le processeur, la mémoire, le disque et de l’électricité. Ces coûts matériels et énergétiques n’ont pas été mesurés. Le run ne fournit aucune mesure de coût ou de latence pour Ollama ou Qwen.

Ce sont des mesures locales après échauffement sur quatre dossiers synthétiques déjà utilisés au développement. Le p95 est descriptif de 20 passages par dossier et sensible aux variations de charge et de cache. Les mesures couvrent la recherche lexicale sans RAG, les devis texte et des images inventoriées sans analyse. La stabilité observée se limite à ces passages et ne mesure pas la qualité des décisions.
