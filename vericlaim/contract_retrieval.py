"""Local keyword search for the synthetic policy, to run before arbitration."""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal


_CONTRACT_PATH = Path("data/synthetic-dataset/contracts/auto-policy-synthetic.md")
_REPO_ROOT = Path(__file__).resolve().parent.parent
_CLAUSE_HEADER = re.compile(r"## Clause (C-[0-9]+) - (\S(?:.*\S)?)\s*")
_SECTION_HEADER = re.compile(r"[ \t]*##(?:[ \t]|$)")
_CLAUSE_LIKE_HEADER = re.compile(r"[ \t]*#+[ \t]*Clause\b", re.IGNORECASE)

# Each English title phrase has French and English query equivalents.
# Match against titles so incidental words in clause bodies do not select them.
_KEYWORDS = {
    "collision damage": ("collision", "choc", "impact"),
    "mechanical failure": ("mechanical failure", "engine failure", "panne mécanique", "panne moteur"),
    "evidence requirement": (
        "evidence requirement", "missing evidence", "missing document",
        "preuve manquante", "preuves manquantes", "pièce manquante", "justificatif manquant",
    ),
    "fraud review": ("fraud review", "revue fraude", "contradiction", "contradictions", "incohérence"),
    "deductible": ("deductible", "franchise"),
}


class ContractFormatError(ValueError):
    """The document does not follow the synthetic policy's clause format."""


@dataclass(frozen=True)
class Clause:
    clause_id: str
    title: str
    text: str
    source_ref: str


@dataclass(frozen=True)
class ClauseMatch:
    clause: Clause
    matched_keywords: tuple[str, ...]


@dataclass(frozen=True)
class ClauseSearchResult:
    matches: tuple[ClauseMatch, ...]

    @property
    def status(self) -> Literal["matched", "no_match"]:
        return "matched" if self.matches else "no_match"


def load_clauses(path: str | Path | None = None) -> tuple[Clause, ...]:
    """Load `## Clause C-01 - Title` sections, preserving their body text."""
    source = _CONTRACT_PATH if path is None else Path(path)
    file_path = _REPO_ROOT / source if path is None else source
    # Preserve internal CRLF and whitespace in the text copied into evidence.
    document = file_path.read_bytes().decode("utf-8-sig")
    if not document.strip():
        raise ContractFormatError("Le document contractuel est vide.")

    lines = document.splitlines(keepends=True)
    sections = []
    seen_ids = set()
    for index, line in enumerate(lines):
        heading = line.rstrip("\r\n")
        match = _CLAUSE_HEADER.fullmatch(heading)
        if match:
            clause_id, title = match.groups()
            if clause_id in seen_ids:
                raise ContractFormatError(f"Identifiant de clause dupliqué : {clause_id}.")
            seen_ids.add(clause_id)
            sections.append((index, clause_id, title))
        elif _CLAUSE_LIKE_HEADER.match(heading) or _SECTION_HEADER.match(heading):
            raise ContractFormatError(f"Titre de clause mal formé à la ligne {index + 1}.")

    if not sections:
        raise ContractFormatError("Le document ne contient aucune clause.")

    clauses = []
    for position, (start, clause_id, title) in enumerate(sections):
        end = sections[position + 1][0] if position + 1 < len(sections) else len(lines)
        body = lines[start + 1:end]
        content_lines = [index for index, line in enumerate(body) if line.strip()]
        if not content_lines:
            raise ContractFormatError(f"La clause {clause_id} ne contient aucun texte.")
        text = "".join(body[content_lines[0]:content_lines[-1] + 1]).rstrip("\r\n")
        clauses.append(Clause(clause_id, title, text, f"{source.as_posix()}#{clause_id}"))
    return tuple(clauses)


def _normalized_words(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " " + " ".join(re.findall(r"[^\W_]+", without_accents)) + " "


def search_clauses(clauses: Iterable[Clause], query: str) -> ClauseSearchResult:
    """Return clauses in document order with the keyword phrases that matched."""
    query_words = _normalized_words(query)
    matches = []
    for clause in clauses:
        title_words = _normalized_words(clause.title)
        matched_keywords = tuple(
            keyword
            for title_phrase, keywords in _KEYWORDS.items()
            if _normalized_words(title_phrase) in title_words
            for keyword in keywords
            if _normalized_words(keyword) in query_words
        )
        if matched_keywords:
            matches.append(ClauseMatch(clause, matched_keywords))
    return ClauseSearchResult(tuple(matches))


def clause_to_evidence(clause: Clause) -> dict:
    """Copy clause text exactly. Confidence refers only to transcription fidelity."""
    return {
        "evidence_id": f"ev-contract-{clause.clause_id.lower()}",
        "source_type": "contract",
        "source_ref": clause.source_ref,
        "claim": clause.text,
        "confidence": 1.0,
        "attributes": {"clause_id": clause.clause_id, "title": clause.title, "text": clause.text},
    }
