# Audit d'alignement avec le challenge VeriClaim

Date: 2026-12-10
Branche verifiee: `BRANCH_SQUAD_XYZ`, integration locale `98a0388`.

## Verdict

Le prototype couvre l'essentiel du niveau intermediaire recommande: validation des dossiers, formulaire + devis texte, EvidenceStore, RAG contractuel avec citations, score heuristique explicable et revue humaine. Le projet n'est pas pret a etre declare entierement termine: une etiquette de risque faible du jeu synthetique contredit les signaux et la clause de revue; decrire le score comme un indicateur heuristique non calibre, sans lui attribuer une valeur de probabilite; les livrables finaux (presentation, rapport attendu par l'equipe, checklist) restent a terminer.

## Exigences principales

| Exigence | Etat | Constat |
| --- | --- | --- |
| Valider le dossier entrant | Conforme | Manifestes, references et fichiers sont valides avant extraction. |
| Analyser deux sources/modalites au niveau intermediaire | Conforme selon l'exemple du README | Le formulaire structure et le devis texte sont analyses. Les images sont inventoriees mais pas analysees; PDF/OCR et audio ne sont pas pris en charge. |
| EvidenceStore structure | Conforme | Schema JSON et validation du store dans le flux. |
| Retrouver les clauses et citer les preuves | Implemente, verification sur les quatre dossiers terminee | Recherche lexicale sur le petit contrat; citation originale jointe par le programme. Voir le tableau RAG ci-dessous. |
| Risque de fraude explicable | Partiellement conforme | Signaux et score heuristiques sont produits. Pas de precision/rappel/F1; le score du cas 004 est en conflit avec son etiquette attendue de risque faible. |
| Decision et revue humaine | Conforme aux decisions/routes attendues du jeu de developpement | Evaluation deterministe: 4/4 decisions, 4/4 routes, 50/50 references existantes. Le jeu est deja utilise pour le developpement, donc ce n'est pas une validation independante. |
| Projet de lettre | Facultatif dans le brief | Non observe dans le depot. |

## Audit du nouveau run RAG sur la branche intégrée

Le run sauvegarde dans `results/rag-eval-local-2026-12-10/` a ete execute sur `BRANCH_SQUAD_XYZ` au commit `98a0388` avec `qwen2.5:1.5b`. Les clauses attendues sont retrouvees et evaluees dans les quatre sorties. Les 16 citations et references source correspondent exactement au texte du contrat; les identifiants d'evidence des 16 assessments existent dans leur EvidenceStore. La revue manuelle des six assessments attendus (C-01/C-05 pour 001, C-03 pour 002, C-01/C-04 pour 003 et C-02 pour 004) les juge appuyes localement par les faits cites. Ce controle est qualitatif, sur le jeu de developpement, et n'est ni une metrique automatisee ni une validation independante.

| Dossier | Clause(s) attendue(s) | Assessment observe et support | Conclusion |
| --- | --- | --- | --- |
| CLM-SYN-001 | C-01, C-05 | C-01: dates de formulaire/police confirment la periode et le controle dommages est compatible. C-05: Python verifie 1850 - 300 = 1550 EUR avec police et devis. | Supporte. C-01 vient du LLM; C-05 du garde-fou Python. |
| CLM-SYN-002 | C-03 | Le formulaire decrit l'incident; le controle de presence montre qu'aucun devis n'est fourni. L'explication ne pretend pas evaluer la raisonnabilite des dommages. | Supporte et correctement marque `unclear`/revue humaine. |
| CLM-SYN-003 | C-01, C-04 | C-01 reste `unclear`, car les donnees ne suffisent pas a verifier la coherence des dommages. C-04 cite l'estimation anterieure au sinistre et l'ecart montant; l'explication dit que ces signaux demandent une revue mais ne prouvent pas la fraude. | Supporte et prudent. Revue fraude attendue. |
| CLM-SYN-004 | C-02 | Le formulaire indique une panne moteur sans collision. Qwen explique l'exclusion C-02 et cite le formulaire; la clause originale est jointe. | Supporte pour la decision `not_covered`. Un conflit de routage subsiste avec C-04, detaille ci-dessous. |

Sur les 16 assessments du nouveau run, 2 sont d'origine LLM et 14 sont des replis Python; les quatre sorties sont `guarded`. Ce ratio ne constitue pas un taux d'exactitude et le challenge n'exige pas que chaque assessment soit genere par le LLM. Les replis prudents sont acceptables quand ils refletent les faits disponibles; le resultat RAG ne doit pas etre presente comme une validation independante.

## Incoherence du cas CLM-SYN-004 a conserver visible

Le dossier declare une panne mecanique sans collision et un montant de 3100 EUR, mais reference `../sample-claim/repair-estimate.txt`, un devis du 2026-11-18 de 1850 EUR, soit dix jours avant l'incident du 2026-11-28. Le moteur releve donc un devis anterieur et un ecart de montant, et calcule un score de fraude de 0.8. Le corrigé du challenge attend pourtant un risque faible et une route automatique, avec refus de couverture par C-02.

La decision de couverture `not_covered` par C-02 est conforme au resultat attendu. C-04, lui, indique que les contradictions materielles appellent une revue fraude. Ne pas masquer ces signaux et ne pas changer la decision/route de reference sans accord de l'equipe. Dans le rapport et la demonstration, expliquer que les donnees synthetiques et l'etiquette attendue sont incoherentes sur le risque/routage de ce cas. Le score 0.8 ne doit pas etre presente comme un niveau de risque valide ou calibre.

## Verification executee

- Suite apres integration: 103 tests reussis, dont 5 tests RAG hors ligne et 2 tests de mesure de performance. Le rapport de verification non-RAG du coequipier est un instantane plus ancien (98 tests sur son commit).
- Evaluation deterministe des quatre cas: 4/4 decisions, 4/4 routes, 50/50 references existantes, 0 echec technique; perturbation avec devis supprime reussie.
- Audit de robustesse: 3/3 scenarios reussis, entrees originales inchangees.
- RAG sur la branche integree: 4/4 commandes reussies; 6/6 clauses attendues retrouvees et evaluees; 16/16 citations et references source exactes; 16/16 assessments ne citent que des identifiants d'evidence existants; 2 assessments LLM et 14 replis Python; quatre sorties `guarded`.
- Le parcours de performance non-RAG a ete mesure separement (echauffement + 20 repetitions par dossier) dans `docs/performance.md`. Les durees du nouveau run RAG figurent dans les metadonnees des sorties; quatre appels ne permettent pas un p95 fiable.

## Niveau avance et remise finale

- Images, audio et orchestration parallele: non implementes. Pas necessaires pour demontrer le niveau intermediaire avec formulaire + document texte; necessaires pour revendiquer une chaine multimodale avancee.
- Arbitre limite a l'EvidenceStore, sans lecture des pieces brutes: implemente et teste.
- Interface Streamlit de demonstration presente, mais pas de portail complet de gestion ni de tableau de bord d'evaluation.
- Quatre durees RAG observees separement; echantillon trop petit pour un p95 fiable et conditions froid/chaud non consignees. En inference locale Ollama, pas de frais d'API hebergee sous cette hypothese; cout materiel/electricite non mesure. Aucune metrique d'extraction champ par champ ni evaluation independante.
- Presentation de 5 a 8 minutes et checklist finale: a terminer. Le rapport PDF est un livrable de l'equipe; il n'est pas present dans le depot inspecte.
