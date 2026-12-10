# Passation de session VeriClaim

Branche de travail de Mustapha Zouid — `mustapha/decision-logic`. La branche commune actuelle est `BRANCH_SQUAD_XYZ`. Avant la livraison dans le fork `douaean`, vérifier que le nom de la branche de livraison correspond au nom exact de l’équipe inscrite. L’intégration dans la branche officielle de l’équipe reste à faire.

## Fonctionnalités terminées

- Validation des manifestes synthétiques, association de la police et vérification des chemins de pièces.
- Extraction indépendante du formulaire, de la police et du devis texte. Un devis manquant ou illisible donne une preuve de contrôle.
- Recherche locale de clauses, calcul du risque expliqué, comparaison des dommages à une granularité commune et arbitrage à partir de l’EvidenceStore validé.
- Orchestration en ligne de commande avec export de l’EvidenceStore, de la décision et de la durée.
- Évaluation des quatre dossiers synthétiques puis d’une copie privée de son devis.
- Audit « Et si… ? » avec suppression du devis, changement d’identifiant et augmentation de franchise. Chaque scénario repart d’une copie et les empreintes SHA-256 contrôlent la préservation des originaux.

## Commandes PowerShell

Depuis la racine du dépôt, avec Python 3.10 dans `.venv`.

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/CLM-SYN-001
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/evaluation
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/scenario-audit
```

Pour rejouer la commande d’un dossier vers un répertoire déjà utilisé, choisir un nouveau dossier ou ajouter `--overwrite` pour remplacer ses sorties. L’évaluation et l’audit créent à chaque appel un nouveau dossier de run.

## Résultats observés

- **96 tests réussis**. Le parcours de `CLM-SYN-001` rend une décision `covered`, route `automatic`, pour **1 550 €**. [Décision exportée](../results/CLM-SYN-001/decision.json)
- Évaluation — 4/4 décisions et 4/4 routages corrects, 50/50 références existantes, aucun échec technique. Les indications qualitatives de risque sont non évaluées. La perturbation avec devis absent passe en revue humaine sans hausse du risque. [Rapport d’évaluation](../results/evaluation/run-p_c9c265/report.md)
- Audit — **3 scénarios réussis**, aucun échec, aucun cas non applicable ni erreur technique. Les empreintes des originaux concordent. Le changement d’identifiant conserve le résultat et l’augmentation de franchise ramène le montant à **1 450 €**. [Rapport d’audit](../results/scenario-audit/run-0y8roowd/report.md)

## Limites

Les images sont inventoriées sans analyse. L’extraction du devis porte sur le texte synthétique UTF-8, sans traitement PDF ni OCR. La recherche de clauses et le rapprochement des dommages reposent sur un vocabulaire lexical limité. Le risque est heuristique et non calibré. Les quatre dossiers ont déjà servi au développement. Les mesures décrivent ces exécutions et ne constituent pas une évaluation indépendante.

## Suite du projet

- Ajouter un affichage interactif des preuves et de leurs citations.
- Finaliser le README et préparer le rapport PDF.
- Préparer la démonstration du dossier couvert, de la revue et de l’audit.
- Intégrer le travail dans la branche officielle d’équipe après vérification de son nom exact dans le fork.
