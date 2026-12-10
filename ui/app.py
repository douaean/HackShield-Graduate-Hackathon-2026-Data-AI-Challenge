"""Interface Streamlit locale pour la démonstration VeriClaim."""

import json
from pathlib import Path
from tempfile import mkdtemp

import streamlit as st

from vericlaim.decision_pipeline import DecisionPipelineError
from vericlaim.input_validation import InputError
from vericlaim.orchestrator import run_claim
from vericlaim.scenario_audit import audit_claim


_ROOT = Path(__file__).resolve().parent.parent
_OUTPUT_ROOT = _ROOT / "results" / "demo-ui"
_AUDIT_CLAIM = "CLM-SYN-001"
_DECISIONS = {"covered": "Couvert", "not_covered": "Non couvert", "human_review": "Revue humaine"}
_ROUTES = {"automatic": "Automatique", "human_review": "Revue humaine", "fraud_review": "Revue fraude"}
_SOURCES = {
    "form": "Formulaire", "pdf": "Document", "contract": "Contrat ou police",
    "image": "Image", "audio": "Audio",
}
_SCENARIOS = {
    "devis-supprime": "Devis supprimé",
    "identifiant-change": "Identifiant changé",
    "franchise-augmentee": "Franchise augmentée de 100 €",
}


def _formatted_number(value, digits):
    return f"{value:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def _amount(value):
    return "Non déterminé" if value is None else f"{_formatted_number(value, 2)} €"


def _score(value):
    return f"{_formatted_number(value, 2)} / 1"


def _error_message(error):
    if isinstance(error, (InputError, DecisionPipelineError)):
        return f"{error.stage} · {error.code} — {error.message}"
    return f"Impossible de lire ou d’enregistrer les résultats ({type(error).__name__})."


def _analyze(claim_id):
    destination = _OUTPUT_ROOT / "analyses"
    destination.mkdir(parents=True, exist_ok=True)
    directory = Path(mkdtemp(prefix="run-", dir=destination))
    result = run_claim(claim_id, directory)
    result["metadata"] = json.loads((directory / "run-metadata.json").read_text(encoding="utf-8"))
    return result


def _download(label, value, filename):
    st.download_button(
        label, json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        file_name=filename, mime="application/json", on_click="ignore",
    )


def _render_analysis(result):
    decision = result["decision"]
    store = result["evidence_store"]
    metadata = result["metadata"]
    st.subheader(f"Synthèse · {decision['claim_id']}")
    for column, label, value in zip(st.columns(4), (
        "Décision", "Route", "Montant admissible", "Indice de risque",
    ), (
        _DECISIONS[decision["decision"]], _ROUTES[decision["route"]],
        _amount(decision["eligible_amount_eur"]), _score(decision["fraud_score"]),
    )):
        column.metric(label, value, border=True)

    st.caption(
        f"Durée mesurée · {_formatted_number(metadata['total_seconds'] * 1000, 2)} ms, "
        "du début de la validation à l’écriture temporaire des fichiers métier, avant leur publication. "
        "L’indice repose sur des règles et ne représente pas une probabilité de fraude."
    )
    checks = [
        evidence["claim"]
        for evidence in store["evidences"]
        if evidence.get("attributes", {}).get("exists") is False
        or evidence.get("attributes", {}).get("readable") is False
    ]
    if checks:
        st.warning("Documents manquants ou inutilisables. " + " ".join(checks))
    if decision["fraud_signals"]:
        with st.expander("Signaux de risque"):
            for signal in decision["fraud_signals"]:
                st.text(signal)

    st.subheader("Motifs et preuves")
    evidence_by_id = {evidence["evidence_id"]: evidence for evidence in store["evidences"]}
    cited = list(dict.fromkeys([
        *decision["citations"],
        *(evidence_id for reason in decision["reasons"] for evidence_id in reason["evidence_ids"]),
        *(evidence_id for error in decision["errors"] for evidence_id in error["evidence_ids"]),
    ]))
    missing = [reference for reference in cited if reference not in evidence_by_id]
    if missing:
        st.error("Preuves citées absentes de l’EvidenceStore. " + ", ".join(missing))

    for reason in decision["reasons"]:
        with st.container(border=True):
            st.write(reason["text"])
            st.caption("Preuves citées")
            st.code(" · ".join(reason["evidence_ids"]), language=None, wrap_lines=True)

    available = [reference for reference in cited if reference in evidence_by_id]
    if available:
        selected = st.selectbox(
            "Consulter une preuve citée", available, index=None,
            placeholder="Choisir un identifiant de preuve", key=f"proof-{decision['claim_id']}",
        )
        if selected is not None:
            item = evidence_by_id[selected]
            attributes = item.get("attributes", {})
            with st.container(border=True):
                st.text(f"Identifiant · {item['evidence_id']}")
                st.text(f"Source · {_SOURCES.get(item['source_type'], item['source_type'])}")
                st.text(f"Référence · {item.get('source_ref') or 'Non renseignée'}")
                st.caption("Affirmation")
                st.text(item["claim"])
                if item["source_type"] == "contract" and attributes.get("clause_id"):
                    st.caption(f"Texte exact de la clause {attributes['clause_id']}")
                    st.code(attributes.get("text") or item["claim"], language=None, wrap_lines=True)
                if attributes:
                    with st.expander("Attributs de la preuve"):
                        st.json(attributes)

    st.subheader("Téléchargements")
    left, right = st.columns(2)
    with left:
        _download("Télécharger l’EvidenceStore", store, f"{decision['claim_id']}-evidence-store.json")
    with right:
        _download("Télécharger la décision", decision, f"{decision['claim_id']}-decision.json")


def _audit_state(state):
    if state is None:
        return {"Décision": "Non exécuté", "Route": "—", "Montant": "—", "Indice de risque": "—"}
    return {
        "Décision": _DECISIONS[state["decision"]], "Route": _ROUTES[state["route"]],
        "Montant": _amount(state["eligible_amount_eur"]), "Indice de risque": _score(state["fraud_score"]),
    }


def _render_audit(audit):
    if audit.get("baseline_error"):
        error = audit["baseline_error"]
        st.error(f"{error['stage']} · {error['code']} — {error['message']}")
    for scenario in audit["scenarios"]:
        label = _SCENARIOS.get(scenario["scenario"], scenario["scenario"])
        st.markdown(f"#### {label}")
        before = _audit_state(scenario.get("before"))
        after = _audit_state(scenario.get("observed"))
        st.table([{"Champ": field, "Avant": value, "Après": after[field]} for field, value in before.items()])
        status = scenario["status"]
        message = f"Contrôle {status} — {scenario['explanation']}"
        if status == "réussi":
            st.success(message)
        elif status in ("échoué", "erreur technique"):
            st.error(message)
        else:
            st.info(message)

    fingerprints = audit.get("original_inputs_sha256", {})
    if fingerprints.get("before") is not None and fingerprints.get("after") is not None:
        if audit["originals_unchanged"]:
            st.success("Empreintes SHA-256 des entrées originales identiques avant et après.")
        else:
            st.error("Les empreintes des entrées originales diffèrent après l’exécution.")
    _download("Télécharger l’audit JSON", audit, f"{audit['claim_id']}-audit.json")


def main():
    st.set_page_config(page_title="VeriClaim", layout="wide")
    st.title("VeriClaim")
    st.markdown("**Démonstration sur données synthétiques**")
    st.caption("Moteur déterministe — sans RAG dans cette version")

    manifest = json.loads((_ROOT / "data" / "synthetic-dataset" / "claims.json").read_text(encoding="utf-8-sig"))
    claim_ids = [entry["claim_id"] for entry in manifest]
    selected = st.selectbox("Dossier synthétique", claim_ids, key="selected-claim")

    analysis_tab, audit_tab = st.tabs(["Décision et preuves", "Et si… ?"])
    with analysis_tab:
        if st.button("Analyser le dossier", type="primary"):
            results = st.session_state.setdefault("analyses", {})
            results.pop(selected, None)
            try:
                with st.spinner("Analyse du dossier…"):
                    results[selected] = _analyze(selected)
            except (InputError, DecisionPipelineError, OSError, ValueError) as error:
                st.error(_error_message(error))
        analysis = st.session_state.get("analyses", {}).get(selected)
        if analysis is not None:
            _render_analysis(analysis)
        else:
            st.info("Lancez l’analyse pour afficher la décision et ses preuves.")

    with audit_tab:
        if selected != _AUDIT_CLAIM:
            st.info(f"Sélectionnez {_AUDIT_CLAIM} pour essayer les trois scénarios d’audit.")
        else:
            st.subheader("Comparer le dossier de référence à trois variantes")
            st.write("L’audit exécute le parcours sur des copies isolées des entrées synthétiques.")
            if st.button("Lancer l’audit « Et si… ? »", type="primary"):
                st.session_state.pop("scenario_audit", None)
                try:
                    with st.spinner("Exécution de l’audit…"):
                        directory = audit_claim(selected, _OUTPUT_ROOT / "audits")
                        st.session_state["scenario_audit"] = json.loads(
                            (directory / "audit.json").read_text(encoding="utf-8")
                        )
                except (OSError, ValueError) as error:
                    st.error(_error_message(error))
            if "scenario_audit" in st.session_state:
                _render_audit(st.session_state["scenario_audit"])

    st.divider()
    st.caption("Les images sont inventoriées sans analyse. Le devis de démonstration est lu en texte UTF-8. "
               "La présence d’une citation atteste que sa preuve est référencée dans l’EvidenceStore.")


if __name__ == "__main__":
    main()
