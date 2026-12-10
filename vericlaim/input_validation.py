"""Load and validate the synthetic input manifests and attachment locations."""

import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path, PureWindowsPath


class InputError(ValueError):
    def __init__(self, code: str, message: str):
        self.stage = "input_validation"
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class Attachment:
    reference: str
    path: Path
    exists: bool


@dataclass(frozen=True)
class ClaimInput:
    claim: dict
    policy: dict
    claim_ref: str
    policy_ref: str
    attachments: tuple[Attachment, ...]


def _invalid_constant(value):
    raise ValueError(f"Constante JSON non valide : {value}.")


def _finite_float(value):
    number = float(value)
    if not isfinite(number):
        raise ValueError("Nombre JSON hors des limites représentables.")
    return number


def _records(path, id_field):
    try:
        records = json.loads(
            path.read_text(encoding="utf-8-sig"), parse_constant=_invalid_constant, parse_float=_finite_float,
        )
    except OSError as error:
        raise InputError("input_unreadable", f"Impossible de lire {path.name}.") from error
    except ValueError as error:
        raise InputError("invalid_json", f"JSON invalide dans {path.name} : {error}") from error
    if not isinstance(records, list):
        raise InputError("invalid_input", f"{path.name} doit contenir une liste.")
    indexed = {}
    for index, record in enumerate(records):
        key = record.get(id_field) if isinstance(record, dict) else None
        if not isinstance(key, str) or not key.strip():
            raise InputError("invalid_input", f"{id_field} absent ou invalide dans {path.name} à l’index {index}.")
        if key in indexed:
            raise InputError(f"duplicate_{id_field}", f"{id_field} dupliqué dans {path.name} : {key}.")
        indexed[key] = (index, record)
    return indexed


def _source_ref(path, data_root):
    return f"{data_root.name}/{path.relative_to(data_root).as_posix()}"


def _resolve_attachment(reference, claims_path, data_root):
    if not isinstance(reference, str) or not reference.strip():
        raise InputError("invalid_input", "Le manifeste contient un chemin de pièce vide ou invalide.")
    windows_path = PureWindowsPath(reference)
    if windows_path.anchor or ":" in reference or "\x00" in reference:
        raise InputError("attachment_outside_data", "Le chemin d’une pièce doit être relatif au manifeste.")
    try:
        # Treat backslashes as separators before checking containment on every host.
        resolved = (claims_path.parent / reference.replace("\\", "/")).resolve()
        if not resolved.is_relative_to(data_root):
            raise InputError("attachment_outside_data", f"Pièce hors du répertoire de données : {reference}.")
        return Attachment(_source_ref(resolved, data_root), resolved, resolved.is_file())
    except (OSError, RuntimeError) as error:
        raise InputError("input_unreadable", f"Impossible de résoudre la pièce : {reference}.") from error


def load_claim_input(data_root: Path, claim_id: str) -> ClaimInput:
    data_root = data_root.resolve()
    dataset = data_root / "synthetic-dataset"
    claims_path = dataset / "claims.json"
    policies_path = dataset / "policies.json"
    claims = _records(claims_path, "claim_id")
    policies = _records(policies_path, "policy_id")
    if claim_id not in claims:
        raise InputError("unknown_claim_id", f"Dossier introuvable : {claim_id}.")
    claim_index, claim = claims[claim_id]
    policy_id = claim.get("policy_id")
    if not isinstance(policy_id, str) or not policy_id.strip():
        raise InputError("invalid_input", "Le dossier doit désigner une police par policy_id.")
    if policy_id not in policies:
        raise InputError("policy_not_found", f"Police introuvable : {policy_id}.")
    policy_index, policy = policies[policy_id]
    manifest = claim.get("attachments", [])
    if not isinstance(manifest, list):
        raise InputError("invalid_input", "attachments doit contenir une liste de chemins.")
    attachments = tuple(_resolve_attachment(ref, claims_path, data_root) for ref in manifest)
    return ClaimInput(
        claim, policy,
        f"{_source_ref(claims_path, data_root)}#/{claim_index}",
        f"{_source_ref(policies_path, data_root)}#/{policy_index}",
        attachments,
    )
