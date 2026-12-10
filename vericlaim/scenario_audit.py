"""Run controlled source-file variations through the synthetic orchestrator."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile, copytree
from tempfile import TemporaryDirectory, mkdtemp

from .input_validation import load_claim_input
from .orchestrator import _CONTRACT, _DATA_ROOT, run_claim
from .risk_assessment import _amount


_CLAIMS = Path("synthetic-dataset/claims.json")
_POLICIES = Path("synthetic-dataset/policies.json")
_FIELDS = ("claim_id", "decision", "route", "fraud_score", "fraud_signals", "eligible_amount_eur")
_RISK = ("fraud_score", "fraud_signals")
_STATUSES = ("réussi", "échoué", "non applicable", "erreur technique")
_SCENARIOS = ("devis-supprime", "identifiant-change", "franchise-augmentee")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _fingerprint(data_root, paths):
    return {
        path.relative_to(data_root).as_posix(): sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        for path in paths
    }


def _copy_inputs(data_root, snapshot, source):
    for relative in (_CLAIMS, _POLICIES, _CONTRACT):
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(data_root / relative, target)
    for reference, attachment in zip(source.claim.get("attachments", []), source.attachments):
        # Recreate the manifest's location with a file copy, never a link to the original.
        target = (snapshot / _CLAIMS.parent / reference.replace("\\", "/")).resolve()
        if not target.is_relative_to(snapshot) or target in {snapshot / path for path in (_CLAIMS, _POLICIES, _CONTRACT)}:
            raise ValueError(f"Emplacement de pièce incompatible avec la copie isolée : {reference}.")
        if attachment.exists:
            target.parent.mkdir(parents=True, exist_ok=True)
            copyfile(attachment.path, target)


def _observed(output):
    return {field: output["decision"][field] for field in _FIELDS}


def _evidence(output, evidence_id):
    return next((item for item in output["evidence_store"]["evidences"] if item["evidence_id"] == evidence_id), {})


def _proofs(output, *evidence_ids):
    proofs = []
    for evidence_id in evidence_ids:
        item = _evidence(output, evidence_id)
        if item:
            proofs.append({
                "evidence_id": evidence_id,
                "source_ref": item.get("source_ref"),
                "attributes": item.get("attributes", {}),
                "cited": evidence_id in output["decision"]["citations"],
            })
    return proofs


def _preserved(before, after, fields):
    return all(before[field] == after[field] for field in fields)


def _delete_estimate(data, source, baseline):
    if baseline["decision"]["decision"] != "covered":
        return None, "Le dossier de référence doit être couvert."
    estimate = _evidence(baseline, "ev-pdf-estimate")
    candidates = [
        ref for ref, attachment in zip(source.claim["attachments"], source.attachments)
        if attachment.exists and attachment.reference == estimate.get("source_ref")
    ] if estimate else []
    if len(candidates) != 1:
        return None, "Aucun devis exploitable unique ne correspond à la preuve de référence."
    target = (data / _CLAIMS.parent / candidates[0].replace("\\", "/")).resolve()
    if not target.is_relative_to(data) or not target.is_file():
        raise ValueError("Le devis à supprimer doit exister dans la copie isolée.")
    target.unlink()
    return {
        "operation": "delete_file", "path": target.relative_to(data).as_posix(),
        "retained_attachment_reference": candidates[0],
    }, None


def _change_claim_id(data, source):
    path = data / _CLAIMS
    claims = _read_json(path)
    original = source.claim["claim_id"]
    existing = {item["claim_id"] for item in claims}
    new_id = f"{original}-AUDIT"
    while new_id in existing:
        new_id += "-AUDIT"
    index = next(index for index, item in enumerate(claims) if item["claim_id"] == original)
    claims[index]["claim_id"] = new_id
    _write_json(path, claims)
    return {"operation": "replace_field", "path": _CLAIMS.as_posix(), "pointer": f"/{index}/claim_id",
            "before": original, "after": new_id}, None


def _raise_deductible(data, source, baseline):
    if baseline["decision"]["decision"] != "covered":
        return None, "Le dossier de référence doit être couvert."
    original = source.policy.get("deductible_eur")
    amount = _amount(original)
    if amount is None:
        return None, "La police de référence doit avoir une franchise exploitable."
    path = data / _POLICIES
    policies = _read_json(path)
    index = next(index for index, item in enumerate(policies) if item["policy_id"] == source.policy["policy_id"])
    raised = amount + Decimal(100)
    new_value = int(raised) if raised == raised.to_integral_value() else float(raised)
    if Decimal(str(new_value)) != raised:
        raise ValueError("La franchise augmentée ne peut pas être représentée exactement.")
    policies[index]["deductible_eur"] = new_value
    _write_json(path, policies)
    return {"operation": "replace_field", "path": _POLICIES.as_posix(), "pointer": f"/{index}/deductible_eur",
            "policy_id": source.policy["policy_id"], "before": original, "after": new_value}, None


def _check(scenario, change, baseline, output, data_name):
    before, after = _observed(baseline), _observed(output)
    if scenario == "devis-supprime":
        check = _evidence(output, "ev-form-estimate-check")
        form = _evidence(output, "ev-form-incident")
        attributes = check.get("attributes", {})
        failures = {
            "revue humaine et montant null": after["decision"] == after["route"] == "human_review"
            and after["eligible_amount_eur"] is None,
            "aucun signal ajouté et score sans hausse": set(after["fraud_signals"]) <= set(before["fraud_signals"])
            and after["fraud_score"] <= before["fraud_score"],
            "contrôle de présence cité": attributes.get("check_type") == "file_presence"
            and attributes.get("exists") is False and attributes.get("expected_path") == f"{data_name}/{change['path']}"
            and check.get("source_ref") == f"{form.get('source_ref')}/attachments"
            and any("ev-form-estimate-check" in reason["evidence_ids"] for reason in output["decision"]["reasons"])
            and not _evidence(output, "ev-pdf-estimate"),
        }
        evidence_ids = ("ev-form-incident", "ev-form-estimate-check", "ev-contract-c-03")
    elif scenario == "identifiant-change":
        failures = {
            "nouvel identifiant dans la décision et le store": after["claim_id"] == change["after"]
            == output["evidence_store"]["claim_id"],
            "décision, route, risque et montant invariants": _preserved(before, after, _FIELDS[1:]),
        }
        evidence_ids = tuple(output["decision"]["citations"])
    else:
        policy = _evidence(output, "ev-contract-policy")
        attrs = policy.get("attributes", {})
        expected_amount = max(Decimal(0), Decimal(str(before["eligible_amount_eur"])) - Decimal(100))
        observed_amount = _amount(after["eligible_amount_eur"])
        failures = {
            "maintien de covered/automatic": (after["decision"], after["route"]) == ("covered", "automatic"),
            "risque invariant": _preserved(before, after, _RISK),
            "montant conforme à la nouvelle franchise": observed_amount == expected_amount,
            "franchise de la police modifiée citée": attrs.get("deductible_eur") == change["after"]
            and attrs.get("policy_id") == change["policy_id"]
            and policy.get("source_ref") == f"{data_name}/{change['path']}#{change['pointer'].rsplit('/', 1)[0]}"
            and any(
                reason["code"] == "eligible_amount" and "ev-contract-policy" in reason["evidence_ids"]
                for reason in output["decision"]["reasons"]
            ),
        }
        evidence_ids = ("ev-contract-policy", "ev-pdf-estimate", "ev-contract-c-05")
    return failures, _proofs(output, *evidence_ids)


def _error(scope, error):
    return {
        "stage": getattr(error, "stage", scope),
        "code": getattr(error, "code", "unexpected_error"),
        "message": getattr(error, "message", str(error)),
    }


def _expected(scenario, before, change):
    if scenario == "devis-supprime":
        return {"decision": "human_review", "route": "human_review", "eligible_amount_eur": None,
                "risk": "Aucun nouveau signal, score sans hausse.", "proof": "Contrôle de présence cité."}
    if scenario == "identifiant-change":
        return {**before, "claim_id": change["after"]}
    return {
        "decision": "covered", "route": "automatic", **{key: before[key] for key in _RISK},
        "eligible_amount_eur": float(max(Decimal(0), Decimal(str(before["eligible_amount_eur"])) - Decimal(100))),
        "proof": "Police modifiée citée dans la raison du montant.",
    }


def _run_scenario(name, parent, snapshot, source, baseline):
    folder = parent / name
    folder.mkdir()
    before = _observed(baseline)
    result = {"scenario": name, "before": before, "change": None, "expected": None,
              "observed": None, "differences": {}, "proofs": []}
    try:
        with TemporaryDirectory(prefix="vericlaim-scenario-") as directory:
            data = Path(directory).resolve() / snapshot.name
            copytree(snapshot, data)
            if name == "devis-supprime":
                change, reason = _delete_estimate(data, source, baseline)
            elif name == "identifiant-change":
                change, reason = _change_claim_id(data, source)
            else:
                change, reason = _raise_deductible(data, source, baseline)
            result["change"] = change
            _write_json(folder / "changes.json", {"scenario": name, "change": change, "reason": reason})
            if reason is not None:
                return {**result, "status": "non applicable", "explanation": reason}
            expected = _expected(name, before, change)
            result["expected"] = expected
            copytree(data, folder / "inputs" / data.name)
            claim_id = change["after"] if name == "identifiant-change" else before["claim_id"]
            output = run_claim(claim_id, folder, data_root=data)
            observed = _observed(output)
            checks, proofs = _check(name, change, baseline, output, data.name)
            rejected = [check for check, passed in checks.items() if not passed]
            result.update(observed=observed, checks=checks, proofs=proofs, differences={
                field: {"before": before[field], "after": observed[field], "changed": before[field] != observed[field]}
                for field in _FIELDS
            })
            return {
                **result,
                "status": "échoué" if rejected else "réussi",
                "explanation": f"Propriétés non vérifiées : {', '.join(rejected)}." if rejected else "Toutes les propriétés du scénario sont vérifiées.",
            }
    except Exception as error:
        details = _error("scenario", error)
        _write_json(folder / "error.json", details)
        return {**result, "status": "erreur technique", "error": details, "explanation": details["message"]}


def _state(state):
    if state is None:
        return "—"
    amount = state["eligible_amount_eur"]
    return f"{state['claim_id']} · {state['decision']} / {state['route']} · risque {state['fraud_score']} · montant {amount if amount is not None else 'null'}"


def _cell(text):
    return text.replace("|", r"\|").replace("\n", " ")


def _report(audit):
    lines = [
        "# Audit « Et si… ? »", "",
        "Trois scénarios contrôlés sur un dossier synthétique. Leur résultat renseigne ces propriétés locales.",
        "",
        "| Scénario | Avant | Après | Statut | Explication |",
        "| --- | --- | --- | --- | --- |",
    ]
    for result in audit["scenarios"]:
        lines.append("| " + " | ".join(_cell(value) for value in (
            result["scenario"], _state(result.get("before")), _state(result.get("observed")),
            result["status"], result["explanation"],
        )) + " |")
    lines.extend(("", "Bilan — " + ", ".join(f"{count} {status}" for status, count in audit["counts"].items()) + "."))
    lines.append(f"\nEmpreintes des entrées originales identiques — {audit['originals_unchanged']}.")
    if audit.get("baseline_error"):
        lines.append(f"\nErreur de référence — {audit['baseline_error']['message']}.")
    for result in audit["scenarios"]:
        lines.extend(("", f"## {result['scenario']}", ""))
        for key, label in (("change", "Modification"), ("expected", "Attendu"), ("differences", "Écarts avant/après")):
            if result.get(key):
                lines.append(f"- {label} — {json.dumps(result[key], ensure_ascii=False)}")
        for proof in result.get("proofs", []):
            lines.append(f"- Preuve — {proof['evidence_id']} · {proof['source_ref']} · citée {proof['cited']}.")
    return "\n".join(lines) + "\n"


def audit_claim(claim_id: str, output_root: Path, *, data_root: Path = _DATA_ROOT) -> Path:
    """Run the reference and three isolated variants, retaining replay inputs and results."""
    data_root = data_root.resolve()
    output_root = output_root.resolve()
    if output_root.is_relative_to(data_root):
        raise ValueError("Le dossier de sortie doit être situé hors des données source.")
    output_root.mkdir(parents=True, exist_ok=True)
    run_dir = Path(mkdtemp(prefix="run-", dir=output_root))
    reference_dir = run_dir / "reference"
    reference_dir.mkdir()
    tracked = [data_root / relative for relative in (_CLAIMS, _POLICIES, _CONTRACT)]
    before = after = None
    baseline = baseline_error = None
    results = []
    try:
        source = load_claim_input(data_root, claim_id)
        for attachment in source.attachments:
            if attachment.path.name in {"expected-results.json", "expected-evidence-store.json"} or attachment.path.name.endswith(".example.json"):
                raise ValueError("Une pièce référencée appartient aux données réservées à l’évaluation.")
            tracked.append(attachment.path)
        before = _fingerprint(data_root, tracked)
        with TemporaryDirectory(prefix="vericlaim-reference-") as directory:
            snapshot = Path(directory).resolve() / "data"
            _copy_inputs(data_root, snapshot, source)
            copytree(snapshot, reference_dir / "inputs" / snapshot.name)
            baseline = run_claim(claim_id, reference_dir, data_root=snapshot)
            for scenario in _SCENARIOS:
                results.append(_run_scenario(scenario, run_dir, snapshot, source, baseline))
    except Exception as error:
        baseline_error = _error("reference", error)
        _write_json(reference_dir / "error.json", baseline_error)
    finally:
        if before is not None:
            try:
                after = _fingerprint(data_root, tracked)
            except OSError as error:
                _write_json(run_dir / "fingerprint-error.json", _error("fingerprints", error))

    completed = {result["scenario"] for result in results}
    for name in _SCENARIOS:
        if name not in completed:
            results.append({"scenario": name, "status": "non applicable",
                            "explanation": "La référence n’a pas pu être exécutée complètement."})
    counts = Counter(result["status"] for result in results)
    audit = {
        "claim_id": claim_id, "baseline": _observed(baseline) if baseline is not None else None,
        "baseline_error": baseline_error, "scenarios": results,
        "counts": {status: counts[status] for status in _STATUSES},
        "original_inputs_sha256": {"before": before, "after": after},
        "originals_unchanged": before is not None and before == after,
    }
    _write_json(run_dir / "audit.json", audit)
    (run_dir / "report.md").write_text(_report(audit), encoding="utf-8")
    return run_dir


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit de robustesse VeriClaim sur des variantes de fichiers.")
    parser.add_argument("--claim-id", required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("results/scenario-audit"))
    args = parser.parse_args(argv)
    try:
        run_dir = audit_claim(args.claim_id, args.output_dir)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    audit = _read_json(run_dir / "audit.json")
    print(json.dumps({"run": run_dir.as_posix(), "counts": audit["counts"], "originals_unchanged": audit["originals_unchanged"]}))
    return int(
        not audit["originals_unchanged"] or audit["baseline_error"] is not None
        or audit["counts"]["échoué"] > 0 or audit["counts"]["erreur technique"] > 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
