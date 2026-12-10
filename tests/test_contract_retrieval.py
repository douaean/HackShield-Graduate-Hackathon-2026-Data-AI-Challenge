import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

from vericlaim.contract_retrieval import (
    ContractFormatError,
    clause_to_evidence,
    load_clauses,
    search_clauses,
)


class ContractRetrievalTests(unittest.TestCase):
    def test_load_five_clauses_with_exact_text_and_source(self):
        clauses = load_clauses()
        self.assertEqual([clause.clause_id for clause in clauses], [f"C-{n:02}" for n in range(1, 6)])
        self.assertEqual(clauses[1].title, "Mechanical failure")
        self.assertEqual(
            clauses[1].text,
            "Mechanical failure without an insured collision is excluded from `collision_damage` coverage.",
        )
        self.assertEqual(
            clauses[1].source_ref,
            "data/synthetic-dataset/contracts/auto-policy-synthetic.md#C-02",
        )

    def test_preserve_multiline_markdown_and_internal_line_endings(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "contract.md"
            body = "First line with two spaces.  \r\n\r\nSecond line with `Markdown`."
            path.write_bytes(f"## Clause C-01 - Collision damage\r\n\r\n{body}\r\n".encode("utf-8"))
            self.assertEqual(load_clauses(path)[0].text, body)

    def test_search_in_french_and_english(self):
        clauses = load_clauses()
        for query, clause_id, keyword in (
            ("Choc latéral au stationnement", "C-01", "choc"),
            ("Collision while parking", "C-01", "collision"),
            ("PANNE MECANIQUE signalée", "C-02", "panne mécanique"),
            ("Engine failure", "C-02", "engine failure"),
            ("Une preuve manquante", "C-03", "preuve manquante"),
            ("Missing evidence", "C-03", "missing evidence"),
            ("Calcul de la franchise", "C-05", "franchise"),
            ("Deductible amount", "C-05", "deductible"),
            ("Contradictions dans les dates", "C-04", "contradictions"),
        ):
            with self.subTest(query=query):
                result = search_clauses(clauses, query)
                self.assertEqual(result.status, "matched")
                self.assertEqual([match.clause.clause_id for match in result.matches], [clause_id])
                self.assertEqual(result.matches[0].matched_keywords, (keyword,))

    def test_multiple_matches_in_document_order(self):
        result = search_clauses(load_clauses(), "Franchise et collision")
        self.assertEqual([match.clause.clause_id for match in result.matches], ["C-01", "C-05"])

    def test_no_match_is_explicit(self):
        result = search_clauses(load_clauses(), "fracture du bras")
        self.assertEqual(result.status, "no_match")
        self.assertEqual(result.matches, ())

    def test_invalid_documents(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "contract.md"
            for contents, message in (
                (" \n", "vide"),
                ("# Titre seul\n", "aucune clause"),
                ("## Clause C-01 : Titre\nTexte", "mal formé"),
                ("## Clause C-01 -   \nTexte", "mal formé"),
                ("## Clause C-01 - Titre\n\n", "aucun texte"),
                ("## Clause C-01 - A\nTexte A\n## Clause C-01 - B\nTexte B", "dupliqué"),
            ):
                with self.subTest(contents=contents):
                    path.write_text(contents, encoding="utf-8")
                    with self.assertRaisesRegex(ContractFormatError, message):
                        load_clauses(path)

    def test_contract_evidence_conforms_to_official_schema(self):
        result = search_clauses(load_clauses(), "collision et franchise")
        evidences = [clause_to_evidence(match.clause) for match in result.matches]
        self.assertEqual([evidence["evidence_id"] for evidence in evidences], ["ev-contract-c-01", "ev-contract-c-05"])
        clause = result.matches[0].clause
        self.assertEqual(evidences[0], {
            "evidence_id": "ev-contract-c-01",
            "source_type": "contract",
            "source_ref": clause.source_ref,
            "claim": clause.text,
            "confidence": 1.0,
            "attributes": {"clause_id": "C-01", "title": clause.title, "text": clause.text},
        })
        store = {
            "claim_id": "CLM-TEST",
            "domain": "auto",
            "evidences": evidences,
            "fraud": {"score": 0, "signals": []},
            "consistency": {"status": "consistent", "issues": []},
        }
        schema_path = Path(__file__).resolve().parents[1] / "contracts" / "evidence-store.schema.json"
        Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(store)
