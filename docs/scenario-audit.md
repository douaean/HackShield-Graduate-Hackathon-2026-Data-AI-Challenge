# Audit de robustesse « Et si… ? »

Depuis la racine du dépôt, avec le Python de `.venv`.

```powershell
& .\.venv\Scripts\python.exe -B -m vericlaim.scenario_audit --claim-id CLM-SYN-001 --output-dir results/scenario-audit
```

L’audit appelle `run_claim` sur une copie de référence des manifestes, de la police, du contrat et des pièces référencées. Chaque variante repart d’une nouvelle copie de cette référence. Les chemins relatifs restent utilisables à l’intérieur des copies. Les règles métier et les sorties des exécutions précédentes sont préservées. L’audit utilise les fichiers sources ordinaires.

| Scénario | Précondition | Propriété vérifiée |
| --- | --- | --- |
| Devis supprimé | Référence couverte avec une preuve de devis exploitable et une pièce unique correspondante | Le fichier copié est supprimé et sa référence reste dans le manifeste. La décision passe en revue humaine, le montant devient `null`, aucun signal de fraude n’est ajouté, le score n’augmente pas et le contrôle de présence est cité. |
| Identifiant changé | La référence a été exécutée | Seul `claim_id` change dans le formulaire source. Le nouvel identifiant apparaît dans le store et la décision. Décision, route, score, signaux et montant sont stables. |
| Franchise augmentée | Référence couverte et franchise exploitable | La franchise augmente de 100 € pour la même police. La couverture automatique et le risque sont stables. Le montant attendu est le montant admissible initial moins 100 €, ramené au minimum à zéro. La preuve de police modifiée est citée dans la raison du montant. |

Chaque exécution crée un dossier `run-*`. Le tableau avant/après est dans `report.md`. Le fichier `audit.json` contient les contrôles, les différences champ par champ, les preuves et les empreintes SHA-256 avant/après. Les empreintes couvrent les manifestes, le contrat et les pièces référencées. Une pièce déjà absente est indiquée par une empreinte `null`.

Les dossiers de la référence et des variantes exécutées contiennent les fichiers d’entrée sous `inputs/data`, ainsi que l’EvidenceStore, la décision et les métadonnées. Le fichier `changes.json` donne l’opération, le chemin et, quand il y en a un, le chemin du champ dans le JSON. Pour rejouer une variante sauvegardée, utiliser `run_claim(identifiant, nouveau_dossier, data_root=chemin_vers_inputs_data)`. Pour le devis supprimé, l’absence du fichier fait partie des entrées sauvegardées. Les copies de travail temporaires sont nettoyées.

Un scénario est **réussi**, **échoué**, **non applicable** ou en **erreur technique**. Les cas non applicables sont comptés à part. Un échec de propriété ou une erreur technique laisse les autres variantes s’exécuter. Une erreur technique produit un fichier `error.json`. La commande retourne un code non nul en cas d’échec, d’erreur technique ou d’empreintes différentes ou indisponibles.

Ces trois scénarios vérifient des propriétés locales du prototype sur un dossier synthétique. Ils ne mesurent pas la fiabilité générale du système.
