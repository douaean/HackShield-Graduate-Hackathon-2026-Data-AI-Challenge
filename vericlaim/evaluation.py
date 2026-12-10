"""Run and compare the synthetic development cases outside the decision pipeline."""

import argparse
import csv
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory, mkdtemp
from time import perf_counter

from .decision_contract import DecisionValidationError, validate_decision
from .input_validation import load_claim_input
from .orchestrator import _CONTRACT, _DATA_ROOT, run_claim


_DATASET = Path("synthetic-dataset")
_DECISIONS = {"covered": "covered", "not_covered": "not_covered", "undetermined": "human_review"}


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _run_case(claim_id, case_dir, data_root):
    case_dir.mkdir()
    started = perf_counter()
    try:
        output = run_claim(claim_id, case_dir, data_root=data_root)
    except Exception as error:
        details = {
            "stage": getattr(error, "stage", "execution"),
            "code": getattr(error, "code", "unexpected_error"),
            "message": getattr(error, "message", str(error)),
        }
        _write_json(case_dir / "error.json", details)
        return {"error": details, "latency_seconds": perf_counter() - started}
    return {"output": output, "latency_seconds": perf_counter() - started}


def _reference_counts(decision, evidence_by_id):
    references = list(decision["citations"])
    for group in ("reasons", "errors"):
        references.extend(ref for item in decision[group] for ref in item["evidence_ids"])
    return sum(ref in evidence_by_id for ref in references), len(references)


def _compare(claim_id, run, expected):
    expected = expected or {}
    required = expected.get("required_citations", [])
    row = {
        "claim_id": claim_id,
        "expected_decision": _DECISIONS.get(expected.get("coverage_decision")),
        "observed_decision": None,
        "expected_route": expected.get("route"),
        "observed_route": None,
        "expected_amount_defined": "eligible_amount_eur" in expected,
        "expected_amount_eur": expected.get("eligible_amount_eur"),
        "observed_amount_eur": None,
        "expected_fraud_risk": expected.get("fraud_risk"),
        "fraud_score": None,
        "observed_fraud_signals": [],
        "fraud_risk_comparison": "non évaluée" if "fraud_risk" in expected else None,
        "expected_clauses": required,
        "observed_clauses": [],
        "references_existing": 0,
        "references_emitted": 0,
        "references_valid": None,
        "latency_seconds": run["latency_seconds"],
        "decision_correct": False,
        "route_correct": False,
        "technical_failure": "error" in run,
        "passed": False,
        "reason": "",
    }
    if "error" in run:
        error = run["error"]
        row["reason"] = f"Échec technique ({error['stage']}/{error['code']}) : {error['message']}"
        return row

    decision, store = run["output"]["decision"], run["output"]["evidence_store"]
    by_id = {item["evidence_id"]: item for item in store["evidences"]}
    contract_refs = {
        evidence_id: item.get("attributes", {}).get("clause_id")
        for evidence_id, item in by_id.items() if item["source_type"] == "contract"
    }
    cited = sorted({contract_refs[ref] for ref in decision["citations"] if isinstance(contract_refs.get(ref), str)})
    existing, emitted = _reference_counts(decision, by_id)
    row.update(
        observed_decision=decision["decision"], observed_route=decision["route"],
        observed_amount_eur=decision["eligible_amount_eur"], fraud_score=decision["fraud_score"],
        observed_fraud_signals=decision["fraud_signals"],
        observed_clauses=cited, references_existing=existing, references_emitted=emitted,
        references_valid=(existing == emitted) if emitted else None,
        decision_correct=(decision["decision"] == row["expected_decision"]),
        route_correct=(decision["route"] == row["expected_route"]),
    )
    differences = []
    try:
        validate_decision(decision, store)
    except DecisionValidationError as error:
        differences.append(f"Sortie v1 invalide ({error.code})")
    if not expected:
        differences.append("Corrigé absent")
    if not row["decision_correct"]:
        differences.append("Décision différente")
    if not row["route_correct"]:
        differences.append("Route différente")
    if row["expected_amount_defined"] and row["expected_amount_eur"] != row["observed_amount_eur"]:
        differences.append("Montant différent")
    missing = sorted(set(required) - set(cited))
    if missing:
        present = sorted(set(missing) & {value for value in contract_refs.values() if isinstance(value, str)})
        differences.append(f"Clauses attendues non citées : {', '.join(missing)}")
        if present:
            differences.append(f"Présentes dans le store : {', '.join(present)}")
    if not row["references_valid"]:
        differences.append("Références invalides ou absentes")
    row.update(passed=not differences, reason=" ; ".join(differences) or "Conforme aux critères comparés.")
    return row


def _rate(count, total):
    return {"count": count, "total": total, "rate": count / total if total else None}


def _metrics(rows):
    count = len(rows)
    return {
        "decision_accuracy": _rate(sum(row["decision_correct"] for row in rows), count),
        "route_accuracy": _rate(sum(row["route_correct"] for row in rows), count),
        "human_referrals": _rate(sum(row["observed_route"] in ("human_review", "fraud_review") for row in rows), count),
        "case_passes": _rate(sum(row["passed"] for row in rows), count),
        "reference_existence": _rate(sum(row["references_existing"] for row in rows), sum(row["references_emitted"] for row in rows)),
        "technical_failures": sum(row["technical_failure"] for row in rows),
        "qualitative_risk_not_evaluated": sum(row["fraud_risk_comparison"] == "non évaluée" for row in rows),
        "mean_latency_seconds": sum(row["latency_seconds"] for row in rows) / count if count else None,
    }


def _perturb(data_root, run_dir, runs):
    baseline = next((run["output"] for run in runs.values() if run.get("output", {}).get("decision", {}).get("decision") == "covered"), None)
    if baseline is None:
        return {"passed": False, "reason": "Aucun dossier couvert disponible comme point de départ."}
    claim_id = baseline["decision"]["claim_id"]
    source = load_claim_input(data_root, claim_id)
    documents = [item for item in source.attachments if item.exists and item.path.suffix.lower() == ".txt"]
    if len(documents) != 1:
        return {"claim_id": claim_id, "passed": False, "reason": "Le dossier couvert n’a pas un devis texte unique."}

    with TemporaryDirectory(prefix="vericlaim-perturbation-") as directory:
        copied_data = Path(directory) / "data"
        inputs = [_DATASET / "claims.json", _DATASET / "policies.json", _CONTRACT]
        inputs.extend(item.path.relative_to(data_root) for item in source.attachments if item.exists)
        for relative in dict.fromkeys(inputs):
            destination = copied_data / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            copyfile(data_root / relative, destination)
        copied_estimate = copied_data / documents[0].path.relative_to(data_root)
        copied_estimate.unlink()
        run = _run_case(claim_id, run_dir / "perturbation", copied_data)

    observed = {"claim_id": claim_id, "removed_estimate": documents[0].reference, "latency_seconds": run["latency_seconds"]}
    if "error" in run:
        return {**observed, "passed": False, "reason": "Échec technique sur la copie perturbée.", "error": run["error"]}
    decision, store = run["output"]["decision"], run["output"]["evidence_store"]
    by_id = {item["evidence_id"]: item for item in store["evidences"]}
    presence = by_id.get("ev-form-estimate-check", {}).get("attributes", {})
    baseline_score = baseline["decision"]["fraud_score"]
    no_new_risk = decision["fraud_score"] == baseline_score and decision["fraud_signals"] == baseline["decision"]["fraud_signals"]
    missing_cited = (
        presence.get("check_type") == "file_presence" and presence.get("exists") is False
        and presence.get("expected_path") == documents[0].reference
        and "ev-form-estimate-check" in decision["citations"] and "ev-pdf-estimate" not in by_id
    )
    passed = (
        decision["decision"] == "human_review" and decision["route"] == "human_review"
        and decision["eligible_amount_eur"] is None and no_new_risk and missing_cited
    )
    return {
        **observed, "passed": passed, "decision": decision["decision"], "route": decision["route"],
        "eligible_amount_eur": decision["eligible_amount_eur"], "baseline_fraud_score": baseline_score,
        "fraud_score": decision["fraud_score"], "no_new_risk": no_new_risk,
        "missing_check_cited": missing_cited, "citations": decision["citations"],
        "reason": "Devis manquant cité en revue humaine, risque inchangé." if passed else "Les critères de perturbation ne sont pas tous satisfaits.",
    }


def _display(value):
    if value is None:
        return "—"
    return str(value).replace("|", r"\|").replace("\n", " ")


def _report(summary, rows):
    metrics = summary["metrics"]
    lines = [
        "# Évaluation VeriClaim",
        "",
        "Ces quatre dossiers ont déjà servi au développement. Les mesures décrivent ces exécutions et ne constituent pas une évaluation indépendante.",
        "",
        "| Dossier | Décision attendue / observée | Route attendue / observée | Montant attendu / observé (€) | Risque attendu / score observé | Clauses attendues / citées | Références existantes / émises | Durée (ms) | Critères comparés |",
        "| --- | --- | --- | --- | ---: | --- | ---: | ---: | --- |",
    ]
    for row in rows:
        expected_amount = _display(row["expected_amount_eur"]) if row["expected_amount_defined"] else "non défini"
        observed_amount = "null" if row["observed_amount_eur"] is None and not row["technical_failure"] else _display(row["observed_amount_eur"])
        clauses = " / ".join(", ".join(row[key]) or "—" for key in ("expected_clauses", "observed_clauses"))
        risk = f"{_display(row['expected_fraud_risk'])} / {_display(row['fraud_score'])}"
        if row["fraud_risk_comparison"]:
            risk += f" ({row['fraud_risk_comparison']})"
        result = "Réussite" if row["passed"] else f"Échec · {_display(row['reason'])}"
        lines.append(
            f"| {_display(row['claim_id'])} | {_display(row['expected_decision'])} / {_display(row['observed_decision'])} "
            f"| {_display(row['expected_route'])} / {_display(row['observed_route'])} "
            f"| {expected_amount} / {observed_amount} | {risk} | {clauses} "
            f"| {row['references_existing']}/{row['references_emitted']} | {row['latency_seconds'] * 1000:.2f} | {result} |"
        )
    lines.extend(("", "## Mesures", ""))
    for key, label in (
        ("decision_accuracy", "Décisions correctes"),
        ("route_accuracy", "Routages corrects"),
        ("human_referrals", "Dossiers en revue humaine ou spécialisée"),
        ("reference_existence", "Références existantes"),
        ("case_passes", "Dossiers satisfaisant tous les critères comparés"),
    ):
        metric = metrics[key]
        rate = "taux non calculable" if metric["rate"] is None else f"{metric['rate']:.1%}"
        lines.append(f"- {label} — {metric['count']}/{metric['total']} ({rate}).")
    lines.append(f"- Échecs techniques — {metrics['technical_failures']}/{len(rows)}.")
    lines.append(
        f"- Comparaisons qualitatives du risque non évaluées — {metrics['qualitative_risk_not_evaluated']}. "
        "Aucun seuil qualitatif prédéfini. Ces comparaisons sont exclues des critères de réussite."
    )
    latency = metrics["mean_latency_seconds"]
    if latency is not None:
        lines.append(f"- Latence moyenne — {latency * 1000:.2f} ms sur {len(rows)} tentatives, export compris.")
    lines.extend((
        "",
        "Le comptage porte sur les occurrences structurées de références dans la décision. L’existence des preuves et leur soutien réel aux affirmations sont deux contrôles distincts. Ce rapport mesure l’existence. Il ne calcule aucune précision, aucun rappel ni F1 de fraude.",
        "",
        "## Signaux de risque observés",
        "",
    ))
    for row in rows:
        if row["observed_fraud_signals"]:
            signals = " ".join(row["observed_fraud_signals"])
            lines.append(f"- {row['claim_id']} — {signals}")
    lines.extend((
        "",
        "## Perturbation · devis référencé supprimé",
        "",
    ))
    perturbation = summary["perturbation"]
    lines.append(f"- Résultat — {'réussite' if perturbation['passed'] else 'échec'}. {perturbation['reason']}")
    if "decision" in perturbation:
        lines.extend((
            f"- Dossier — {perturbation['claim_id']}. Décision {perturbation['decision']}, route {perturbation['route']}, montant {json.dumps(perturbation['eligible_amount_eur'])}.",
            f"- Score de risque avant et après — {perturbation['baseline_fraud_score']} puis {perturbation['fraud_score']}.",
            f"- Latence — {perturbation['latency_seconds'] * 1000:.2f} ms.",
            f"- Citations — {', '.join(perturbation['citations'])}.",
        ))
    return "\n".join(lines) + "\n"


def evaluate(output_root: Path, *, data_root: Path = _DATA_ROOT) -> Path:
    """Execute the real inputs before reading the correction and export a new run."""
    data_root = data_root.resolve()
    claims = _read_json(data_root / _DATASET / "claims.json")
    claim_ids = [claim["claim_id"] for claim in claims]
    if not claim_ids or len(set(claim_ids)) != len(claim_ids):
        raise ValueError("La liste des dossiers à évaluer doit être non vide et sans identifiants dupliqués.")
    output_root.mkdir(parents=True, exist_ok=True)
    run_dir = Path(mkdtemp(prefix="run-", dir=output_root))
    runs = {
        claim_id: _run_case(claim_id, run_dir / f"case-{index:02}", data_root)
        for index, claim_id in enumerate(claim_ids, 1)
    }
    # The correction is consumed only after all development cases have run.
    labels = _read_json(data_root / _DATASET / "expected-results.json")
    expected = {label["claim_id"]: label for label in labels}
    if len(expected) != len(labels):
        raise ValueError("Le corrigé contient des identifiants dupliqués.")
    rows = [_compare(claim_id, runs[claim_id], expected.get(claim_id)) for claim_id in claim_ids]
    for index, row in enumerate(rows, 1):
        row["artifacts"] = f"case-{index:02}"
    summary = {
        "evaluation_set": "development",
        "independent_evaluation": False,
        "metrics": _metrics(rows),
        "cases": rows,
        "perturbation": _perturb(data_root, run_dir, runs),
    }
    _write_json(run_dir / "summary.json", summary)
    with (run_dir / "cases.csv").open("w", encoding="utf-8-sig", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: ", ".join(value) if isinstance(value, list) else value for key, value in row.items()})
    (run_dir / "report.md").write_text(_report(summary, rows), encoding="utf-8")
    return run_dir


def main(argv=None):
    parser = argparse.ArgumentParser(description="Évaluer la chaîne VeriClaim sur le jeu synthétique de développement.")
    parser.add_argument("--output-dir", type=Path, default=Path("results/evaluation"), help="Dossier parent des exécutions.")
    args = parser.parse_args(argv)
    run_dir = evaluate(args.output_dir)
    print((run_dir / "report.md").read_text(encoding="utf-8"))
    print(f"Résultats enregistrés dans {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
