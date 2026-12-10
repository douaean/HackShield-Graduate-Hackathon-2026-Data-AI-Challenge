# Raccordement de l’extraction et de la décision VeriClaim

## Point d’entrée

`vericlaim.decision_pipeline.analyze_evidence(evidence_store, contract_clauses)` reçoit un dictionnaire EvidenceStore v1 et une `Sequence[Clause]`. Le chargeur `load_clauses()` fournit directement un `tuple[Clause, ...]`. Chaque `Clause` contient `clause_id`, `title`, `text` et `source_ref`. Une liste d’objets `Clause` convient également.

```python
from vericlaim.contract_retrieval import load_clauses
from vericlaim.decision_pipeline import analyze_evidence

clauses = load_clauses()

# extracted_store est le dictionnaire remis par l'extraction.
result = analyze_evidence(extracted_store, clauses)
enriched_store = result["evidence_store"]
decision = result["decision"]
```

L’appel à `load_clauses()` se fait côté appelant. L’extraction lit les pièces et produit leurs preuves. `analyze_evidence` valide ces preuves, sélectionne et ajoute les clauses en mémoire, calcule le risque et la cohérence des dommages, valide le store enrichi, puis le remet à l’arbitre. L’arbitre reçoit uniquement ce store et retourne la décision v1 validée.

La recherche prépare les clauses de justificatifs et de contradictions. Le type d’incident oriente également la recherche vers les clauses de collision et de franchise, ou vers l’exclusion de panne mécanique. La description apporte des mots-clés supplémentaires. Une clause absente du store et des résultats de recherche reste indisponible. Une preuve contractuelle existante est réutilisée si elle correspond à la clause chargée. L’absence du titre est acceptée pour les preuves v1 existantes. Tout autre écart de contenu sous le même identifiant donne une erreur.

## Preuves et champs à transmettre

Le store doit contenir les champs officiels `claim_id`, `domain`, `evidences`, `fraud` et `consistency`. Les rôles et champs ci-dessous alimentent les contrôles. Les preuves sont identifiées par leur rôle dans le store courant.

| Preuve et type | Champs dans `attributes` |
| --- | --- |
| `ev-form-incident` (`form`) | `policy_id`, `incident.date`, `incident.type`, `incident.description`, `estimated_amount_eur` |
| `ev-pdf-estimate` (`pdf`), si disponible | `estimate_date`, `amount_eur`, `damage_areas`. Utiliser `document_format: "text/plain"` pour le devis texte de démonstration. |
| `ev-contract-policy` (`contract`) | `policy_id`, `effective_from`, `effective_to`, `coverage`, `deductible_eur` |

Transmettre des dates calendaires `YYYY-MM-DD` et des montants numériques finis et non négatifs en euros. Garder la description d’origine du formulaire et les zones relevées dans le devis comme observations indépendantes. Pour un nouveau dossier, initialiser `fraud` à `{"score": 0, "signals": []}` et `consistency` à `{"status": "ambiguous", "issues": ["analysis_pending"]}`. L’analyse consomme cet état d’attente lorsqu’elle recalcule le risque.

Omettre les preuves et champs indisponibles. Un contrôle de présence effectué par l’extraction peut être transmis comme preuve `form` distincte, avec `attributes.check_type` valant `file_presence` ou `manifest_completeness` et `attributes.exists` valant `false`. Lorsqu’un contrôle nécessaire ne peut être réalisé, l’analyse documente l’insuffisance et l’arbitre peut demander une revue avec les preuves disponibles. Une pièce manquante ne contribue pas au score de fraude.

## Retour et erreurs

Le retour contient `evidence_store`, la copie enrichie avec notamment `consistency.damage_check`, et `decision`, la décision v1 qui cite les preuves originales du store. Une revue humaine ou fraude est une décision valide. Une erreur qui empêche de produire une sortie valide lève `DecisionPipelineError` avec les attributs `stage`, `code` et `message`. Le code et l’exception d’origine sont conservés.

| Étape | Exemples de codes |
| --- | --- |
| `input_validation` | `evidence_store_invalid`, `duplicate_evidence_id`, `invalid_evidence_role`, `invalid_contract_clauses`, `duplicate_clause_id` |
| `contract_retrieval` | `contract_evidence_conflict` |
| `risk_assessment` | `fraud_conflict` |
| `damage_consistency`, `output_validation` | `evidence_store_invalid` |
| `arbitration` | `risk_not_finalized`, `no_citable_evidence`, `citation_invalid` |

## Dépendances et tests

Depuis la racine du dépôt, avec le Python 3.10 de `.venv` sous PowerShell.

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Le pipeline réutilise les dépendances installées pour le schéma officiel. Les tests de raccordement couvrent des preuves synthétiques et l’EvidenceStore d’exemple v1.

## Exécution depuis les fichiers synthétiques

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim --claim-id CLM-SYN-001 --output-dir results/CLM-SYN-001
```

La commande lit les manifestes, associe la police par `policy_id`, extrait le devis et charge le contrat avant d’appeler `analyze_evidence`. Les chemins des pièces sont résolus depuis le dossier de `claims.json`, à l’intérieur de `data/`. Elle écrit `evidence-store.json`, `decision.json` et `run-metadata.json`. Le temps monotone dans les métadonnées va du début de la validation à l’écriture temporaire des deux fichiers métier. La publication des fichiers se fait ensuite. En présence d’un résultat existant, la commande renvoie `output_exists`. Ajouter `--overwrite` autorise son remplacement.

Le parseur lit les lignes libellées d’un devis UTF-8 et prend en charge les montants en euros. Le vocabulaire traduit les portières avant et arrière et les ailes avant, avec le côté explicitement écrit, ainsi que les pare-chocs avant et arrière. Par exemple, « portière arrière droite » devient `right_rear_door`. Les termes inconnus restent en clair et les libellés d’origine restent dans `damage_areas_raw`. Les vrais PDF et l’OCR sont hors périmètre. Les images sont inventoriées dans les métadonnées avec `analyzed: false`.

Un devis non référencé, absent, illisible ou non pris en charge produit une preuve de contrôle liée au manifeste. Un devis illisible utilise `check_type: "document_readability"` et `readable: false`. Les erreurs qui bloquent le traitement sont imprimées en JSON sur la sortie d’erreur avec `stage`, `code` et `message`.

Le test d’intégration exécute le parcours réel de `CLM-SYN-001`. L’évaluation des quatre cas officiels contre le corrigé reste à faire.
