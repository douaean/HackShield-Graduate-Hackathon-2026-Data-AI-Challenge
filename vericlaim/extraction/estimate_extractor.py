"""Parse the labeled text estimate used by the synthetic dataset."""

from decimal import Decimal
from math import isfinite
import re
import unicodedata

from ..risk_assessment import _date


_LABELS = {
    "reference": "reference",
    "date du devis": "estimate_date",
    "estimate date": "estimate_date",
    "montant total ttc": "total",
    "total amount": "total",
    "zone": "areas",
    "zones": "areas",
    "damage areas": "areas",
}
_PARTS = {
    **{f"portiere {position} {side}": f"{en_side}_{en_position}_door"
       for position, en_position in (("avant", "front"), ("arriere", "rear"))
       for side, en_side in (("gauche", "left"), ("droite", "right"))},
    "aile avant gauche": "left_front_wing",
    "aile avant droite": "right_front_wing",
    "pare chocs avant": "front_bumper",
    "pare chocs arriere": "rear_bumper",
}
_CODES = {value.replace("_", " "): value for value in _PARTS.values()}
_TOTAL = re.compile(r"([0-9]+(?:[ \u00a0\u202f][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*([A-Za-z]{3}|€)")


class EstimateExtractionError(ValueError):
    """The text does not supply an unambiguous estimate supported by v1."""


def _normalize(text):
    plain = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[^\W_]+", "".join(c for c in plain if not unicodedata.combining(c))))


def parse_estimate(text: str, source_ref: str) -> dict:
    fields = {}
    for line in text.splitlines():
        label, separator, value = line.partition(":")
        field = _LABELS.get(_normalize(label)) if separator else None
        if field is not None:
            if field in fields or not value.strip():
                raise EstimateExtractionError(f"Champ du devis vide ou répété : {label}.")
            fields[field] = value.strip()

    required = ("reference", "estimate_date", "total", "areas")
    missing = [name for name in required if name not in fields]
    if missing:
        raise EstimateExtractionError(f"Champs du devis introuvables : {', '.join(missing)}.")
    if _date(fields["estimate_date"]) is None:
        raise EstimateExtractionError("Date du devis invalide. Format attendu : YYYY-MM-DD.")
    total = _TOTAL.fullmatch(fields["total"])
    if total is None:
        raise EstimateExtractionError("Impossible de lire le montant ou la devise du devis.")
    raw_amount, raw_currency = total.groups()
    if raw_currency.upper() not in ("EUR", "€"):
        raise EstimateExtractionError("Devise du devis non prise en charge. EUR attendu.")
    amount = Decimal(re.sub(r"\s+", "", raw_amount).replace(",", "."))
    number = float(amount)
    if not isfinite(number) or Decimal(str(number)) != amount:
        raise EstimateExtractionError("Montant du devis impossible à représenter avec la précision d’origine.")

    raw_areas = [part.strip() for part in re.split(r"[,;]|\b(?:et|and)\b", fields["areas"], flags=re.IGNORECASE)]
    if not all(raw_areas):
        raise EstimateExtractionError("Liste des zones du devis mal formée.")
    areas = []
    for part in raw_areas:
        normalized = _normalize(part)
        areas.append(_PARTS.get(normalized) or _CODES.get(normalized) or part)
    return {
        "evidence_id": "ev-pdf-estimate",
        "source_type": "pdf",
        "source_ref": source_ref,
        "claim": f"Devis {fields['reference']} du {fields['estimate_date']}, total {amount} EUR.",
        "confidence": 1.0,
        "attributes": {
            "document_format": "text/plain",
            "reference": fields["reference"],
            "estimate_date": fields["estimate_date"],
            "amount_eur": int(amount) if amount == amount.to_integral_value() else number,
            "currency": "EUR",
            "damage_areas": areas,
            "damage_areas_raw": raw_areas,
        },
    }
