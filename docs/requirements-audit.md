# Audit des exigences VeriClaim

Date: 2026-12-10

Perimetre: BRIEF.md, RESULTS_EXPECTATIONS.md, SUBMISSION.md, etat local du depot et sorties verifiees. Les resultats synthetiques ont servi au developpement; ils ne constituent pas une validation independante.

## Verdict

Le prototype couvre le niveau intermediaire recommande sur le plan fonctionnel: formulaire + devis texte, EvidenceStore, recherche contractuelle avec citations, score heuristique explicable et revue humaine. La qualite semantique du RAG reste insuffisamment demontree: sur les 16 evaluations de clauses de `results/rag-eval-v3`, 2 ont ete conservees comme interpretations du LLM et 14 ont ete produites par les garde-fous Python. Les quatre sorties RAG sont marquees `guarded`.

## Exigences principales

| Exigence du brief | Etat observe | Preuve / limite |
| --- | --- | --- |
| Valider le dossier entrant | Conforme | Validation des manifestes, references et fichiers dans le pipeline et tests d'extraction. |
| Analyser deux modalites au niveau intermediaire | Conforme si formulaire + document texte sont comptes comme deux modalites, selon l'exemple du README du depot | Le formulaire structure et le devis texte sont traites. Les images sont inventoriees mais non analysees; PDF/OCR et audio ne sont pas pris en charge. Aucune analyse visuelle de photos n'est livree. |
| Produire un EvidenceStore structure | Conforme | Schema JSON present et validation utilisee avant/apres traitement. |
| Rechercher les clauses et citer les preuves | Structure presente, qualite partielle | Recherche lexicale des cinq clauses. Les citations de clauses sont ajoutees depuis la source originale; les references exportees aux preuves existent. Les explications Qwen sont souvent remplacees par `unclear`/garde-fous. Pour CLM-SYN-004, le modele a omis C-02 et cite une clause non retrouvee; le systeme a journalise l'erreur et produit un repli prudent. |
| Calculer un risque de fraude explicable | Partiellement conforme | Signaux heuristiques explicites et scores calcules. La precision, le rappel et le F1 ne sont pas mesures; le rapport indique que les comparaisons qualitatives de fraude ne sont pas evaluees. |
| Decider et envoyer les cas ambigus a un humain | Conforme sur les cas fournis | Les quatre decisions/routes attendues sont observees; CLM-SYN-002 et CLM-SYN-003 sont envoyes en revue. Le score ne constitue pas une preuve de fraude. |
| Lettre de sortie | Non observee | Le brief dit « si possible »; ce point est facultatif. |

## Verification executee

- `python -B -m unittest discover -s tests -v`: 101 tests reussis, dont 5 tests RAG hors ligne.
- Evaluation deterministe sur les quatre dossiers: decisions 4/4, routes 4/4, references existantes 50/50, echecs techniques 0/4. Une perturbation avec devis supprime a reussi.
- Audit de scenarios: 3/3 reussis; les fichiers sources originaux sont restes inchanges.
- Fichiers de verification: `results/evaluation/full-review/run-hcy5o2gs/report.md` et `results/scenario-audit/full-review/run-u0l8px_v/report.md`.
- Evaluation RAG locale avec `qwen2.5:1.5b`: sorties sauvegardees sous `results/rag-eval-v4/`. Sur 16 assessments, 2 sont d'origine LLM (C-01 pour CLM-SYN-001 et C-02 pour CLM-SYN-004) et 14 d'origine `python_guardrail`; les quatre statuts sont `guarded`. C-03 indique correctement l'absence du devis dans CLM-SYN-002. Les references existantes sont validees mecaniquement, mais leur soutien semantique n'est pas mesure.
- Conflit a resoudre pour CLM-SYN-004: le fallback C-04 affirme que les signaux de date/montant demandent une revue fraude, tandis que la decision automatique `not_covered` suit le resultat attendu du jeu. Le score fraude observe est 0.8 alors que l'etiquette attendue est faible. Le rapport d'evaluation exclut deja cette comparaison qualitative; la demo doit expliquer la precedence ou documenter l'incoherence des donnees.
- Les quatre dossiers sont des donnees de developpement visibles et deja utilisees pour regler le prototype. Aucun resultat ne prouve la generalisation a des sinistres reels ou a un jeu independant.

Une correction de portabilite a ete faite dans l'export: publication sans ecrasement avec creation exclusive de fichiers, sans dependance aux liens durs. Les 101 tests et l'evaluation ont ensuite reussi. Les textes de repli C-03/C-04 utilisent maintenant la disponibilite du devis et les signaux de risque enregistres; les tests RAG hors ligne les couvrent, mais il faut encore regenerer les sorties Ollama.

## Niveau avance et livrables finaux

- Analyse des images, audio et orchestration multimodale parallele: non implementees.
- Arbitre limite a l'EvidenceStore, sans lecture des pieces brutes: implemente et couvert par tests.
- Portail de revue et tableau de bord d'evaluation: non observes; le projet est CLI.
- Mesures de cout, p95 de latence, extraction champ par champ et soutien semantique des citations: non fournies. La latence moyenne du rapport deterministe n'inclut pas l'appel Ollama et ne doit pas etre presentee comme latence RAG.
- Interface utilisateur, presentation de 5 a 8 minutes et rapport PDF final: non presents dans le depot inspecte. `SUBMISSION.md` reste a cocher selon les livrables effectivement termines.

## Prochaines priorites

1. Resoudre/documenter le conflit C-04/C-02 et risque/route du CLM-SYN-004 avant de presenter les explications RAG comme coherentes avec la decision finale.
2. Etendre les tests RAG hors ligne aux erreurs Ollama, a la validation de toutes les references et a l'orchestration.
3. Decider et documenter explicitement si formulaire + devis texte suffisent pour le niveau intermediaire; ne pas presenter les images comme analysees.
4. Mesurer separement la latence RAG et evaluer le soutien semantique des citations sur des exemples non utilises au developpement.
5. Completer l'interface, le rapport PDF, la presentation et la checklist de soumission dans la repartition hors RAG.
