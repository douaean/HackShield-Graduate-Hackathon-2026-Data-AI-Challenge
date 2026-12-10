# VeriClaim — Rapport de soumission HackShield 2026

**Objet** — Tri et arbitrage explicable de sinistres automobiles

**Équipe** — SQUAD_XYZ

**Branche de livraison** — `BRANCH_SQUAD_XYZ`, fork `douaean/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge`

**Version commune vérifiée** — `aa53c3f8fbdeabc24f7b06c5f2c27906fb8cb49d`

Les vérifications reproduites et les mesures archivées sont identifiées séparément. [README](../README.md) · [Checklist](../SUBMISSION.md) · [Grille d’évaluation](../EVALUATION.md) · [Résultats attendus](../RESULTS_EXPECTATIONS.md)

## 1. Équipe

| Information | Valeur |
| --- | --- |
| Équipe inscrite | SQUAD_XYZ |
| Membre | Mustapha Zouid |
| Membre | Douae Annasri |
| Branche de livraison | `BRANCH_SQUAD_XYZ` |

Les e-mails des membres figurent uniquement dans le PDF privé de soumission.

## 2. Problème et objectifs

Une déclaration de sinistre automobile, un devis et une police peuvent contenir des informations partielles ou contradictoires. VeriClaim les rapproche pour produire une décision expliquée, un montant admissible lorsque le dossier le permet et des signaux de risque consultables. Un gestionnaire peut remonter de chaque motif aux preuves et aux clauses utilisées. Le routage distingue le traitement automatique, la revue humaine et la revue fraude. Le prototype couvre les collisions et le cas d’exclusion de panne mécanique prévu par le contrat synthétique. [Sujet](../BRIEF.md)

## 3. Données et sources

| Source | Utilisation |
| --- | --- |
| [Formulaires JSON](../data/synthetic-dataset/claims.json) | Type et description, date, montant déclaré, identifiant de police et pièces. |
| [Polices JSON](../data/synthetic-dataset/policies.json) | Police associée, dates de validité, garanties et franchise. |
| [Contrat synthétique](../data/synthetic-dataset/contracts/auto-policy-synthetic.md) | Clauses de collision, d’exclusion, de justificatifs, de revue fraude et de franchise. |
| [Devis texte UTF-8](../data/sample-claim/repair-estimate.txt) | Référence, date, montant et zones de dommages. |
| [Illustrations SVG](../data/sample-claim/) | Inventaire et contrôle de présence. Le contenu visuel n’est pas analysé. |
| [Corrigé synthétique](../data/synthetic-dataset/expected-results.json) | Réservé à l’évaluateur après exécution. |

Le parcours traite deux types d’informations, le formulaire et le document texte. Les entrées d’assurance sont synthétiques. VehiDE n’a pas été utilisé. [Guide des données](../DATASETS.md) · [Méthode de comparaison](evaluation.md)

## 4. Architecture et parcours

```text
Validation → extraction → EvidenceStore → recherche lexicale des clauses
→ risque et cohérence → arbitre → décision validée
→ option CLI --rag : explications contractuelles ajoutées au store → export
```

- **Validation et extraction.** Le code Python fixe l’ordre des étapes, associe la police par identifiant et contrôle que les chemins des pièces restent dans le répertoire de données. Le formulaire, le devis et la police donnent des preuves distinctes. Un devis absent ou illisible produit un constat citable. [Orchestrateur](../vericlaim/orchestrator.py) · [Raccordement](decision-handoff.md)
- **EvidenceStore.** Les pièces brutes sont lues en amont. L’arbitre reçoit uniquement le store validé. Chaque preuve porte un identifiant et une référence à la source. Les clauses sélectionnées deviennent elles-mêmes des preuves. Le validateur contrôle le format, l’existence des références et la correspondance entre les clauses des motifs et les preuves contractuelles citées. [Schéma](../contracts/evidence-store.schema.json) · [Conventions v1](../proposals/formats/README.md) · [Validateur](../vericlaim/decision_contract.py)
- **Risque et cohérence.** Un devis antérieur au sinistre ajoute **0,5**. Un écart absolu dépassant à la fois **500 €** et **20 % du devis** ajoute **0,3**. Le cumul est plafonné à **1,0**. Une pièce absente produit un constat sans ajouter de points. Le rapprochement des zones est lexical. Un choc latéral et une portière gauche peuvent concorder sur la zone générale, tandis que le côté déclaré reste inconnu. Les deux sources restent distinctes. [Risque](../vericlaim/risk_assessment.py) · [Cohérence des dommages](../vericlaim/damage_consistency.py)
- **Arbitrage.** L’arbitre vérifie la police et la période, puis examine l’exclusion, les contradictions et la suffisance des preuves. La couverture automatique d’une collision exige les garanties, les clauses et les preuves applicables. Le montant admissible est le devis moins la franchise, ramené au minimum à zéro et arrondi au centime. Une revue laisse le montant à `null`. [Arbitre](../vericlaim/arbitration.py)

## 5. Technologies, méthodes et apports au kit de départ

Le moteur utilise Python 3.10 et JSON Schema. Streamlit fournit l’interface locale avec des dépendances séparées. Le code ajouté couvre l’extraction, la recherche de clauses, le risque, la cohérence, l’arbitrage et la validation. Le dépôt contient aussi les commandes de traitement, les tests, l’évaluation, l’audit et la mesure de latence. Le schéma déclare une propriété facultative `contract_rag` pour les explications produites en CLI. Le schéma d’origine au commit `0209b9e` autorise les propriétés supplémentaires à la racine. Les champs historiques sont inchangés. Les 13 EvidenceStores archivés contrôlés, avec et sans RAG, valident sous le schéma d’origine et celui de la livraison. [Installation et commandes](../README.md) · [Code](../vericlaim/) · [Tests](../tests/) · [Interface](../ui/app.py) · [Schéma](../contracts/evidence-store.schema.json)

## 6. RAG contractuel local

Le CLI active le RAG avec `--rag`. Le modèle exact des traces v4 est **`qwen2.5:1.5b`**, servi par Ollama. La recherche lexicale sélectionne les clauses, puis le programme envoie au modèle ces clauses, les faits pertinents de l’EvidenceStore et des contrôles calculés en Python. La réponse est un JSON structuré avec une appréciation (`supports`, `does_not_establish` ou `unclear`), une explication et des identifiants de preuves. L’arbitrage a déjà rendu sa décision. Qwen fournit des explications et ne choisit ni la décision, ni la route, ni le montant, ni le score. [Mode RAG](contract-rag.md) · [Orchestration](../vericlaim/orchestrator.py)

Le programme rattache lui-même la citation exacte et sa référence. Il contrôle les identifiants, les preuves requises et la compatibilité avec des faits calculés. Une clause non retrouvée est écartée. Une appréciation manquante ou incompatible peut être remplacée par un repli prudent et journalisé dans `guardrail_events`. Les interprétations conservées de Qwen portent `origin: llm`. Les replis portent `origin: python_guardrail`. `guarded` indique l’intervention d’un garde-fou. Les erreurs de connexion ou les sorties irrécupérables remontent explicitement. [Implémentation](../vericlaim/contract_rag.py) · [Tests des garde-fous](../tests/test_contract_rag.py)

Les **quatre sorties v4** sont `guarded`. Sur **16 appréciations**, **2** sont des interprétations conservées de Qwen (C-01 sur 001 et C-02 sur 004) et **14** des replis Python. La relecture des fichiers confirme **16/16 citations et références source exactes** et des identifiants existants dans **16/16 appréciations**. Le dépôt documente une revue qualitative du soutien des clauses attendues. Les comptes d’origine et de traçabilité ne mesurent pas l’exactitude générale de Qwen. [Sorties RAG v4](../results/rag-eval-v4/) · [Audit des exigences](requirements-audit.md)

## 7. Tests et protocole

| Série | Révision et périmètre | Protocole |
| --- | --- | --- |
| Vérification reproduite | `aa53c3f`, environnement isolé. Code, tests, schéma et dépendances de la branche commune. | Python 3.10.0, Streamlit 1.61.0, suite hors ligne et AppTest. Inspection visuelle de 001 dans Chrome sans fenêtre. |
| Évaluation déterministe archivée | Sorties archivées dans `7226418` et présentes dans la branche commune. Le SHA du lancement n’est pas inscrit dans les métadonnées. | Quatre dossiers comparés au corrigé et suppression du devis sur une copie de 001. [Synthèse](../results/evaluation/full-review/run-hcy5o2gs/summary.json) |
| Audit archivé | Sorties archivées dans `7226418`, SHA d’exécution non inscrit. | Variantes isolées, comparaison des décisions et empreintes SHA-256. [Audit JSON](../results/scenario-audit/full-review/run-u0l8px_v/audit.json) |
| Benchmark sans RAG archivé | Branche personnelle, base `4af8de6`, publié avec `90407ea`. | Un échauffement puis 20 passages séquentiels par dossier. [Protocole](performance.md) |
| RAG v4 archivé | Traces ajoutées par `7226418`, SHA d’exécution non inscrit. | Quatre exécutions historiques avec `--rag` et `qwen2.5:1.5b`. Vérification des citations depuis les fichiers. [Traces](../results/rag-eval-v4/) |

La vérification isolée a reproduit **103 tests réussis**, dont **5 tests hors ligne** des contrôles RAG. Le `pip check` était sans erreur. AppTest a reproduit les parcours 001 et 002, le texte exact de C-01 et les trois scénarios d’audit, avec empreintes identiques. Aucun modèle ni benchmark n’a été relancé pour le présent rapport. [Tests RAG](../tests/test_contract_rag.py) · [Guide UI](demo-ui.md)

## 8. Résultats du parcours déterministe

| Dossier | Décision et route | Montant observé | Score | Clauses citées |
| --- | --- | ---: | ---: | --- |
| CLM-SYN-001 | Couvert, automatique | 1 550 € | 0,0 | C-01, C-03, C-05 |
| CLM-SYN-002 | Revue humaine | Non déterminé | 0,0 | C-03 |
| CLM-SYN-003 | Revue humaine, route fraude | Non déterminé | 0,8 | C-01, C-04 |
| CLM-SYN-004 | Non couvert, automatique | 0 € | 0,8 | C-02 |

Le run archivé compte **4/4 décisions** et **4/4 routages** conformes, **2/4 dossiers orientés vers un humain**, **50/50 occurrences de références existantes** et **0/4 échec technique**. Le corrigé ne définit pas de montants attendus. Pour 001, le moteur déduit **300 €** de franchise du devis de **1 850 €**. Le dossier 002 cite le contrôle de devis manquant. La suppression du devis sur une copie de 001 entraîne aussi une revue, avec montant non déterminé et score inchangé à **0,0**. [Rapport d’évaluation](../results/evaluation/full-review/run-hcy5o2gs/report.md) · [Décision 001](../results/evaluation/full-review/run-hcy5o2gs/case-01/decision.json) · [Décision perturbée](../results/evaluation/full-review/run-hcy5o2gs/perturbation/decision.json)

L’audit archivé compte **3/3 réussites**. La suppression du devis déclenche une revue sans hausse du risque. Le changement d’identifiant conserve les champs de décision. Une hausse de franchise de **100 €** maintient la couverture et ramène le montant à **1 450 €**. Les empreintes originales concordent. Ces propriétés ont également été vérifiées par AppTest sur `aa53c3f`. [Rapport d’audit](../results/scenario-audit/full-review/run-u0l8px_v/report.md)

## 9. Erreurs, divergences et limites

**CLM-SYN-004.** Le corrigé indique `low` et le moteur obtient **0,8**. Le devis réutilisé de **1 850 €** est daté du 18 novembre 2026, soit **10 jours** avant le sinistre déclaré, dont le montant est de **3 100 €**. L’écart de **1 250 €** active le signal de montant en plus de celui de date. Pour la couverture, l’exclusion C-02 pour panne mécanique déclarée sans collision prévaut sur la branche de revue des contradictions. Les signaux restent visibles et la clause C-04 soulève un enjeu de revue. La réutilisation de la pièce et la priorité des règles demandent une clarification. Les éléments disponibles n’établissent pas une erreur certaine du dataset. [Décision 004](../results/evaluation/full-review/run-hcy5o2gs/case-04/decision.json) · [Contrat](../data/synthetic-dataset/contracts/auto-policy-synthetic.md)

**Portée des résultats.** Le jeu a servi au développement. Ses répétitions n’ajoutent aucun dossier indépendant. Le score n’est pas calibré et le risque qualitatif n’est pas évalué. Le jeu ne fournit pas de vérité terrain sur la fraude. La précision, le rappel, le F1 et les taux de faux positifs ne sont pas mesurés. L’existence des références et l’exactitude des citations se vérifient dans les fichiers. Le soutien réel d’une affirmation exige un contrôle distinct. La proportion de replis limite l’évaluation des explications de Qwen. Les images, l’OCR, l’audio et la qualité d’extraction sur des pièces variées restent hors du périmètre vérifié. [Évaluation](evaluation.md) · [Limites du RAG](RAG_NEXT_STEPS.md)

## 10. Latence, coût et améliorations

**Sans RAG.** Le run d’évaluation archivé donne **15,87 ms** en moyenne sur les quatre dossiers, export compris. Le benchmark historique séparé a enregistré **80 passages mesurés réussis** après **quatre échauffements réussis**. Le chronomètre couvre l’appel complet à l’orchestrateur et la publication des fichiers. Le p95 est la 19e durée triée parmi les 20 mesures de chaque dossier. [Évaluation archivée](../results/evaluation/full-review/run-hcy5o2gs/summary.json) · [Protocole](performance.md) · [Mesures brutes](../results/performance/run-zsax5_n9/attempts.csv)

| Dossier | Échauffement (ms) | Moyenne (ms) | Médiane (ms) | p95 (ms) |
| --- | ---: | ---: | ---: | ---: |
| CLM-SYN-001 | 16,66 | 16,87 | 16,92 | 19,67 |
| CLM-SYN-002 | 13,65 | 16,23 | 15,98 | 18,98 |
| CLM-SYN-003 | 17,17 | 19,92 | 19,03 | 25,40 |
| CLM-SYN-004 | 15,48 | 17,54 | 16,15 | 20,81 |

**Avec RAG.** Les quatre durées v4 archivées sont **32,84 s**, **4,27 s**, **4,60 s** et **4,20 s** dans l’ordre des dossiers. La moyenne est de **11,48 s** et la médiane de **4,43 s**. C’est la durée totale déclarée dans les métadonnées, étape Ollama comprise. L’inférence seule et les conditions de chargement ne sont pas mesurées séparément dans cette série. Aucun p95 ni comparaison contrôlée avec le benchmark lexical n’en est déduit. [Métadonnées v4](../results/rag-eval-v4/)

**Coût.** Le parcours local déterministe ne génère pas de frais d’API. Lorsque le service Ollama est entièrement local et sans API externe, les frais d’API hébergée sont également nuls. Le matériel, l’énergie et l’exploitation n’ont pas été chiffrés. [Coûts et limites](performance.md)

**Améliorations prioritaires.** Constituer un jeu indépendant et annoter le soutien des motifs. Clarifier ensuite le rapprochement des devis et les règles de revue, puis vérifier la fidélité des interprétations du modèle avec davantage de cas. Un protocole séparera chargement à froid et exécution à chaud. Les images et l’OCR nécessitent des preuves et des données autorisées adaptées.

## 11. Démonstration

L’interface Streamlit exécute le moteur déterministe, affiche les motifs et permet de consulter les preuves et le texte des clauses. Elle exporte l’EvidenceStore, la décision et l’audit en JSON. Le RAG se présente séparément en CLI. La présentation s’appuie sur des sorties CLI RAG archivées, explicitement identifiées comme telles. Le déroulé reste proposé et aucune répétition finale n’est attestée. [Guide UI](demo-ui.md) · [Commande RAG](contract-rag.md)

| Temps proposé | Déroulé |
| --- | --- |
| 0:00–1:00 | Présenter le besoin, le formulaire et le devis texte, puis la frontière de l’arbitre. |
| 1:00–2:30 | Analyser 001, montrer le montant et ouvrir le devis et une clause. |
| 2:30–3:30 | Analyser 002, montrer le contrôle de présence et le montant non déterminé. |
| 3:30–5:00 | Lancer « Et si… ? », comparer les variantes et vérifier les empreintes. |
| 5:00–6:15 | Présenter la commande CLI sans lancer le modèle, puis une sortie archivée qui distingue Qwen d’un repli Python. |
| 6:15–7:00 | Résumer les résultats, le dossier 004 et les limites. |

Ce déroulé de sept minutes respecte la plage de cinq à huit minutes prévue par la checklist. [Format de démonstration](../SUBMISSION.md)

## 12. Correspondance avec les consignes de remise AXA

| Exigence confirmée | Réalisation et preuve | Limite ou action restante |
| --- | --- | --- |
| Code complet dans le fork sur `BRANCH_<Squad Name>` | Équipe SQUAD_XYZ, branche `BRANCH_SQUAD_XYZ`. [Code](../vericlaim/) · [Interface](../ui/app.py) | Vérifier le hash publié avant la remise. |
| README d’installation et d’exécution | Installation Windows, CLI et Streamlit documentés. [README](../README.md) · [Guide UI](demo-ui.md) | Les parcours UI utilisent le moteur déterministe. |
| Résultats des tests synthétiques | Tests reproduits, résultats sélectionnés des quatre dossiers et audit. [Évaluation](../results/evaluation/full-review/run-hcy5o2gs/report.md) · [Audit](../results/scenario-audit/full-review/run-u0l8px_v/report.md) | Jeu de développement, sans évaluation indépendante. |
| Rapport PDF obligatoire | Rapport de soumission avec équipe, membres, e-mails dans le PDF privé, méthode, résultats, erreurs, limites, temps et coût. | Canal précis de remise du PDF à confirmer. |
| Échéance | Formulation communiquée : « December 11th at midnight ». | Aucun fuseau ni instant plus précis confirmé. |
| Aucun secret ni donnée personnelle réelle sur GitHub | Entrées d’assurance synthétiques, version publique sans e-mails. [Consignes relatives aux données](../DATASETS.md) | Les coordonnées sont réservées au PDF privé. |
| Au moins deux types d’informations | Formulaire et devis texte. [Extraction](decision-handoff.md) | Images inventoriées sans analyse. |
