# Passation de session VeriClaim

## Mise à jour après intégration

La branche `mustapha/decision-logic` a été intégrée localement dans `BRANCH_SQUAD_XYZ`, commit `98a0388`. Cette branche contient maintenant le prototype CLI et l'interface de démonstration Streamlit (`ui/app.py`). La vérification post-intégration consignée dans `docs/requirements-audit.md` rapporte 103 tests réussis, l'évaluation des quatre dossiers et trois scénarios d'audit réussis. L'interface a été validée auparavant sur l'environnement du coéquipier, mais son démarrage n'a pas été répété dans l'environnement post-intégration. Les anciennes sections de cette passation décrivent l'état pré-intégration et sont conservées comme historique; les tâches ci-dessous reflètent le statut actuel.

La note d'origine concernait la branche de travail de Mustapha Zouid, `mustapha/decision-logic`, avant son intégration. La branche commune actuelle est `BRANCH_SQUAD_XYZ`; le commit `98a0388` contient cette intégration locale. Avant la publication finale dans le fork `douaean`, vérifier que le nom de la branche de livraison correspond au nom exact de l'équipe inscrite.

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

- L'affichage interactif des preuves et citations est présent dans l'interface Streamlit intégrée.
- Finaliser la démonstration de 5 à 8 minutes et la présentation.
- Préparer le rapport PDF si demandé par l'équipe et mettre à jour `SUBMISSION.md` selon les livrables réellement présents.
- Refaire une installation propre et vérifier les commandes de remise sur l'environnement cible. Le rapport de performance existant appartient au commit pré-intégration; relancer le benchmark sur la branche finale si ses chiffres sont présentés comme ceux de la livraison.
- Confirmer le nom exact de la branche de livraison attendu par l'équipe avant publication.
