# VeriClaim — Rapport de soumission HackShield 2026

**HackShield Graduate Hackathon · Tri et arbitrage explicable de sinistres automobiles**  
**Équipe :** Squad XYZ · **Branche GitHub :** `BRANCH_SQUAD_XYZ` · **Date :** 10 décembre 2026

## 1. Équipe

| Information | Valeur |
| --- | --- |
| **Nom exact de l'équipe inscrite** | **Squad XYZ** |
| **Branche de livraison (fork)** | `BRANCH_SQUAD_XYZ` (`douaean/HackShield-Graduate-Hackathon-2026-Data-AI-Challenge`) |
| **Membre 1 — Contact & RAG / Évaluation** | **Douae Annasri** (`annasridouae3@gmail.com`) — Module RAG contractuel local (`--rag`, Ollama `qwen2.5:1.5b`), garde-fous Python (`python_guardrail`), validation des citations, évaluation RAG v4 et audit d'alignement. |
| **Membre 2 — Moteur déterministe & UI** | **Mustapha Zouid** (`mustaphazouid@yahoo.com`) — Pipeline déterministe (`vericlaim/`), orchestration, contrat `EvidenceStore`, recherche lexicale, règles de risque et cohérence, arbitrage, audit de scénarios, benchmarks de latence et interface Streamlit. |

## 2. Description du projet et objectifs

Une déclaration de sinistre automobile, un devis de réparation et une police d'assurance peuvent contenir des informations partielles, manquantes ou contradictoires. **VeriClaim** (périmètre *niveau intermédiaire recommandé*) rapproche ces sources pour produire une décision explicable et traçable (`covered`, `not_covered` ou `human_review`), un montant admissible calculé après franchise lorsque le dossier le permet, et un score de risque heuristique accompagné de signaux explicites. Chaque motif renvoie vers des identifiants uniques enregistrés dans un `EvidenceStore` validé et vers les citations exactes des clauses applicables.

## 3. Données et sources utilisées

Le prototype utilise exclusivement le jeu synthétique fourni dans le dépôt (aucune donnée personnelle réelle ni dataset externe non autorisé ; VehiDE n'a pas été utilisé) :

| Source dans le dépôt | Rôle dans le pipeline |
| --- | --- |
| `data/synthetic-dataset/claims.json` | Formulaires de sinistres (`CLM-SYN-001` à `004`) : type, description, date, montant déclaré, police et liste des pièces. |
| `data/synthetic-dataset/policies.json` | Polices associées (`POL-SYN-AUTO-001` à `004`) : période de validité, garanties et franchise en euros. |
| `data/synthetic-dataset/contracts/auto-policy-synthetic.md` | Contrat synthétique de 5 clauses (`C-01` collision, `C-02` panne mécanique, `C-03` justificatifs, `C-04` revue fraude, `C-05` franchise). |
| `data/sample-claim/repair-estimate.txt` | Devis texte UTF-8 (`DEV-001`) : référence, date, montant en euros et zones de dommages. |
| `data/sample-claim/*.svg` | Pièces visuelles inventoriées dans `run-metadata.json` (`analyzed: false`, pas d'analyse d'image). |
| `data/synthetic-dataset/expected-results.json` | Corrigé réservé exclusivement au module d'évaluation après exécution. |
