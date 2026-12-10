"""Compare independently extracted damage locations at a shared granularity."""

from copy import deepcopy
import re
import unicodedata

from .decision_contract import _STORE_VALIDATOR, _validate_schema


_FORM = "ev-form-incident"
_ESTIMATE = "ev-pdf-estimate"
_PARTS = {
    "left front door": ("lateral", "left"),
    "right front door": ("lateral", "right"),
    "left rear door": ("lateral", "left"),
    "right rear door": ("lateral", "right"),
    "left front wing": ("lateral", "left"),
    "right front wing": ("lateral", "right"),
    "portiere avant gauche": ("lateral", "left"),
    "portiere avant droite": ("lateral", "right"),
    "portiere arriere gauche": ("lateral", "left"),
    "portiere arriere droite": ("lateral", "right"),
    "aile avant gauche": ("lateral", "left"),
    "aile avant droite": ("lateral", "right"),
    "front bumper": ("front", None),
    "pare chocs avant": ("front", None),
    "rear bumper": ("rear", None),
    "pare chocs arriere": ("rear", None),
}
_ZONES = {
    "lateral": (
        r"\b(?:choc|impact|collision) (?:lateral(?:e)?(?: (?:a |(?:sur le )?cote )?(?:gauche|droit(?:e)?))?|(?:sur le )?cote (?:gauche|droit))\b",
        r"\b(?:lateral|side|(?:left|right)(?: hand)? side) (?:impact|collision)\b",
        r"\b(?:impact|collision) (?:on )?(?:the )?(?:left|right) side\b",
        r"\blateral impact (?:on the )?(?:left|right)\b",
    ),
    "front": (r"\b(?:choc|impact|collision) (?:frontal(?:e)?|a l avant)\b", r"\b(?:front|frontal) (?:impact|collision)\b"),
    "rear": (r"\b(?:choc|impact|collision) (?:arriere|a l arriere)\b", r"\brear (?:impact|collision)\b"),
}
_SIDES = {
    "left": r"\b(?:lateral(?:e)? (?:a )?gauche|cote gauche|left(?: hand)? side|lateral impact (?:on the )?left)\b",
    "right": r"\b(?:lateral(?:e)? (?:a )?droit(?:e)?|cote droit|right(?: hand)? side|lateral impact (?:on the )?right)\b",
}
_UNSUPPORTED_QUALIFIERS = re.compile(
    r"\b(?:sans|aucun|pas|ni|no|not|without|possible|possibly|peut etre|incertain|uncertain|probably|probablement)\b"
)
_LIMITS = [
    "Comparaison lexicale des zones et du côté explicitement déclaré.",
    "La liste du devis peut être partielle. La comparaison ne vérifie ni la causalité, ni la fraude, ni les images.",
]


def _normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(re.findall(r"[^\W_]+", plain))


def _declared_observation(attributes):
    incident = attributes.get("incident")
    description = incident.get("description") if isinstance(incident, dict) else None
    if not isinstance(description, str) or not description.strip():
        return {"description": None, "zones": [], "sides": []}
    text = _normalize(description)
    if _UNSUPPORTED_QUALIFIERS.search(text):
        return {"description": description, "zones": [], "sides": []}
    phrases = {
        zone: [match.group() for pattern in patterns for match in re.finditer(pattern, text)]
        for zone, patterns in _ZONES.items()
    }
    zones = [zone for zone, matches in phrases.items() if matches]
    # Only attach a side to a recognized lateral-impact expression.
    sides = []
    if zones == ["lateral"]:
        sides = [side for side, pattern in _SIDES.items() if any(re.search(pattern, phrase) for phrase in phrases["lateral"])]
    return {"description": description, "zones": zones, "sides": sides}


def _estimate_observation(attributes):
    areas = attributes.get("damage_areas")
    if not isinstance(areas, list) or not all(isinstance(area, str) and area.strip() for area in areas):
        return {"parts": [], "zones": [], "sides": [], "unknown_parts": []}
    mapped = [_PARTS.get(_normalize(area)) for area in areas]
    return {
        "parts": list(areas),
        "zones": sorted({part[0] for part in mapped if part}),
        "sides": sorted({part[1] for part in mapped if part and part[1]}),
        "unknown_parts": [area for area, part in zip(areas, mapped) if part is None],
    }


def _compare(declared, estimate):
    if not declared["zones"] or not estimate["parts"] or estimate["unknown_parts"]:
        return "insufficient", "location_unavailable", "La zone déclarée ou une pièce du devis manque ou ne peut pas être interprétée."
    if len(declared["zones"]) != 1 or declared["zones"] != estimate["zones"]:
        return "insufficient", "no_comparable_zone", "Une zone commune pour les dommages du devis ne peut pas être établie."
    declared_sides, estimate_sides = declared["sides"], estimate["sides"]
    if len(declared_sides) > 1 or (declared_sides and len(estimate_sides) > 1):
        return "insufficient", "ambiguous_side", "Les indications de côté sont trop ambiguës pour être rapprochées."
    if declared_sides and estimate_sides and declared_sides != estimate_sides:
        return (
            "contradictory", "opposite_sides",
            "Le choc déclaré et les pièces du devis désignent explicitement des côtés opposés pour la même zone latérale.",
        )
    if declared_sides and estimate_sides:
        return "compatible", "shared_zone_and_side", "Les deux sources concordent sur la zone générale et sur le côté."
    return "compatible", "shared_general_zone", "Les deux sources concordent sur la zone générale. Le côté reste non vérifié."


def check_damage_consistency(evidence_store: dict) -> dict:
    """Derive the damage check from the original evidence, ignoring any cached result."""
    evidence_ids = []
    sources = {}
    for evidence_id, source_type in ((_FORM, "form"), (_ESTIMATE, "pdf")):
        matches = [item for item in evidence_store["evidences"] if item["evidence_id"] == evidence_id]
        if len(matches) == 1 and matches[0]["source_type"] == source_type:
            evidence_ids.append(evidence_id)
            sources[evidence_id] = matches[0].get("attributes", {})
    declared = _declared_observation(sources.get(_FORM, {}))
    estimate = _estimate_observation(sources.get(_ESTIMATE, {}))
    status, rule, reason = _compare(declared, estimate)
    unchecked = ["part"]
    if rule not in ("shared_zone_and_side", "opposite_sides"):
        unchecked.append("side")
    if status == "insufficient":
        unchecked.append("zone")
    return {
        "status": status,
        "observations": {"declared": declared, "estimate": estimate},
        "evidence_ids": evidence_ids,
        "rule": rule,
        "reason": reason,
        "unchecked_dimensions": unchecked,
        "limits": list(_LIMITS),
    }


def assess_damage_consistency(evidence_store: dict) -> dict:
    """Return a validated copy with the derived result under consistency.damage_check."""
    _validate_schema(_STORE_VALIDATOR, evidence_store, "evidence_store_invalid")
    enriched = deepcopy(evidence_store)
    enriched["consistency"]["damage_check"] = check_damage_consistency(evidence_store)
    _validate_schema(_STORE_VALIDATOR, enriched, "evidence_store_invalid")
    return enriched
