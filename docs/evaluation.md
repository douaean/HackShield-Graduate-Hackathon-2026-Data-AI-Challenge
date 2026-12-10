# Évaluation de la chaîne synthétique

Depuis la racine du dépôt, sous PowerShell avec le Python 3.10 de `.venv`.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
& .\.venv\Scripts\python.exe -B -m vericlaim.evaluation --output-dir results/evaluation
```

Chaque appel crée un répertoire `run-*` distinct. Il contient `summary.json`, `cases.csv`, `report.md`, les sorties individuelles sous `case-*` et la reprise du dossier perturbé sous `perturbation`. Un cas en échec technique a un fichier `error.json` avec `stage`, `code` et `message`. Les autres dossiers continuent à être traités.

## Comparaison

L’évaluateur prend les identifiants dans `claims.json` et appelle la même chaîne que la commande de traitement d’un dossier. Il ouvre `expected-results.json` après les quatre appels métier. Les résultats attendus restent dans l’évaluateur.

| Corrigé | Comparaison v1 |
| --- | --- |
| `coverage_decision` | Comparé à `decision`. `undetermined` correspond à `human_review`. Les valeurs `covered` et `not_covered` se comparent directement. |
| `route` | Comparaison directe, avec `human_review` et `fraud_review` comptées comme orientations humaines. |
| `required_citations` | Toutes les clauses attendues doivent figurer parmi les clauses effectivement citées. On relève `attributes.clause_id` dans les preuves contractuelles référencées par la décision. Les citations supplémentaires sont acceptées. |
| `eligible_amount_eur` | Comparé uniquement si le champ est défini dans le corrigé. Les quatre entrées officielles actuelles ne définissent aucun montant attendu. |
| `fraud_risk` | L’étiquette qualitative est affichée à côté du score heuristique avec la mention « non évaluée ». En l’absence de seuils qualitatifs prédéfinis, cette dimension est exclue des critères de réussite. Aucun label de fraude réelle, calcul de précision, rappel ou F1 n’en est déduit. |

Les taux de décision, de routage et de revue utilisent tous les dossiers tentés, y compris les échecs techniques. Le taux de références utilise les occurrences émises dans `decision.citations`, `reasons[].evidence_ids` et `errors[].evidence_ids`. Le taux est indéfini si le dénominateur est nul. Il mesure l’existence des preuves dans l’EvidenceStore. La validation structurelle v1 est contrôlée séparément du soutien réel des affirmations, qui ne fait pas l’objet d’une mesure dans cette évaluation.

La latence du tableau mesure chaque appel complet côté évaluateur avec une horloge monotone, export compris, et entre dans la moyenne même en cas d’échec. Les fichiers `run-metadata.json` contiennent la durée interne du traitement par l’orchestrateur, mesurée avant publication.

## Perturbation

L’évaluateur sélectionne un dossier effectivement couvert. Il copie les manifestes, le contrat et les pièces existantes de ce dossier dans un répertoire temporaire. Il supprime physiquement la copie du devis tout en conservant sa référence dans le manifeste. La même chaîne traite cette copie. Le test demande une revue humaine avec montant nul au sens JSON (`null`), la citation du contrôle de présence et un score et des signaux de risque inchangés. Le résultat est présenté à part des quatre dossiers de développement.

Les quatre dossiers ont déjà servi au développement. Les résultats décrivent le comportement du prototype sur ce jeu connu et ne mesurent pas sa généralisation.

## Lecture des résultats

- `CLM-SYN-003` obtient la revue fraude attendue. C-04 justifie le routage. C-01 explique les conditions de couverture, avec citation de la police et du formulaire pour les vérifications de garantie et de période. La couverture reste en suspens en raison des contradictions matérielles.
- `CLM-SYN-004` obtient le refus automatique attendu avec C-02. Le corrigé indique un risque qualitatif faible. Le score observé est de 0,8, car ce cas réutilise le devis de carrosserie de 1 850 €, antérieur au sinistre déclaré et différent du montant déclaré de 3 100 €. La réutilisation de la pièce crée une ambiguïté dans les données et l’arbitre conserve les deux signaux même en appliquant l’exclusion. La comparaison ne convertit pas ce score en étiquette qualitative.
