# Démonstration Streamlit de VeriClaim

## Statut après intégration

L'interface Streamlit a été intégrée dans `BRANCH_SQUAD_XYZ` (commit `98a0388`). La vérification finale enregistrée sur cette branche compte 103 tests réussis. Le contrôle interactif ci-dessous a été effectué auparavant sur l'environnement Python 3.10 du coéquipier; le nombre de 98 tests correspond à cet instantané et n'est pas le total après intégration. Streamlit n'étant pas installé dans l'environnement utilisé pour la vérification finale, le démarrage de l'interface n'a pas été répété sur le commit d'intégration.

L’interface présente les dossiers synthétiques, les décisions motivées, les preuves citées et l’audit « Et si… ? ». Elle appelle directement l’orchestrateur Python et l’audit existants. La recherche contractuelle est lexicale dans cette version.

## Installation et lancement sous PowerShell

Depuis la racine du dépôt, avec Python 3.10. Exécuter la première commande si `.venv` n’existe pas encore.

```powershell
py -3.10 -m venv .venv
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m pip install -r requirements-decision.txt
& .\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt -c requirements-decision.txt
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -B -m streamlit run ui/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Ouvrir `http://127.0.0.1:8501` dans le navigateur, puis arrêter le serveur avec `Ctrl+C` dans le terminal. L’interface fonctionne sans clé API ni modèle. Streamlit et ses dépendances sont séparés dans `requirements-ui.txt`.

## Parcours de démonstration

1. Sélectionner `CLM-SYN-001`, puis cliquer sur **Analyser le dossier**. Lire la synthèse puis choisir une référence dans **Consulter une preuve citée**. Les clauses affichent le texte conservé dans l’EvidenceStore.
2. Sélectionner `CLM-SYN-002` et lancer l’analyse. L’écran de synthèse apparaît après le clic. La preuve de contrôle indique pourquoi le devis est indisponible.
3. Revenir à `CLM-SYN-001`, ouvrir **Et si… ?** et lancer l’audit. Les trois comparaisons sont calculées à partir de copies isolées. Le message sur les empreintes apparaît uniquement si les empreintes avant et après sont disponibles.

Chaque clic d’analyse crée un répertoire distinct sous `results/demo-ui/analyses/`. La consultation des preuves et les téléchargements réutilisent le résultat en mémoire pour le dossier sélectionné. Un nouveau clic sur **Analyser le dossier** relance le traitement. L’audit écrit ses fichiers sous `results/demo-ui/audits/` dans un dossier de run distinct.

La durée affichée provient de `run-metadata.json`. Elle couvre le début de la validation jusqu’à l’écriture temporaire des fichiers métier, avant leur publication. Les images sont inventoriées sans analyse. Le devis de démonstration est lu comme texte UTF-8. L’EvidenceStore, la décision et l’audit sont exportables en JSON.

## Vérification locale

Streamlit 1.61.0 a été installé et vérifié sur Python 3.10.0. Les 98 tests existants passent. Le démarrage du serveur local et l’affichage du dossier couvert ont été vérifiés dans Chrome sans fenêtre. Les vérifications Streamlit AppTest ont exercé le dossier couvert, le dossier sans devis, le changement de sélection, la consultation du texte d’une clause, la détection d’une référence absente, la présence des boutons de téléchargement et les trois scénarios d’audit.
