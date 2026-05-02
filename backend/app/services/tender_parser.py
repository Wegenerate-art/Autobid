from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Any


CPV_RE = re.compile(r"\b\d{8}(?:-\d)?\b")


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, set):
        return list(value)
    return [value]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(float(value))
    if isinstance(value, dict):
        for key in ("eng", "en", "ENG", "deu", "de", "DEU", "fra", "fr", "FRA"):
            if key in value:
                text = _text(value[key])
                if text:
                    return text
        for item in value.values():
            text = _text(item)
            if text:
                return text
        return ""
    if isinstance(value, (list, tuple, set)):
        return " ".join(text for text in (_text(item) for item in value) if text).strip()
    return str(value).strip()


def _normalize_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _walk_key_values(value: Any):
    if isinstance(value, dict):
        for key, item in value.items():
            yield _normalize_key(key), item
            yield from _walk_key_values(item)
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _walk_key_values(item)


def _find_first(raw_data: dict[str, Any], aliases: set[str]) -> str:
    normalized_aliases = {_normalize_key(alias) for alias in aliases}
    for key, value in _walk_key_values(raw_data):
        if key in normalized_aliases:
            text = _text(value)
            if text:
                return text
    return ""


def _find_all(raw_data: dict[str, Any], aliases: set[str]) -> list[str]:
    normalized_aliases = {_normalize_key(alias) for alias in aliases}
    values: list[str] = []
    for key, value in _walk_key_values(raw_data):
        if key in normalized_aliases:
            values.extend(item for item in (_text(entry) for entry in _as_list(value)) if item)
    return _dedupe(values)


def _find_cpv_codes(raw_data: dict[str, Any]) -> list[str]:
    codes: list[str] = []
    for key, value in _walk_key_values(raw_data):
        if "cpv" not in key:
            continue
        text = _text(value)
        codes.extend(match.group(0) for match in CPV_RE.finditer(text))
    return _dedupe(codes)


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        key = text.lower()
        if text and key not in seen:
            seen.add(key)
            result.append(text)
    return result


def _number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        text = _text(value).replace(",", "")
        match = re.search(r"\d+(?:\.\d+)?", text)
        return float(match.group(0)) if match else None


def _deadline(value: Any) -> str | None:
    text = _text(value)
    return text or None


def _language(portal_id: str | None, raw_data: dict[str, Any], url: str | None, existing: Any = None) -> str | None:
    explicit = _text(existing) or _find_first(raw_data, {"language", "languages", "notice_language", "submission_language", "notice-language"})
    if explicit:
        return explicit
    if (portal_id or "").lower() == "bund":
        return "German"
    if "ENG" in (url or "") or "/en/" in (url or "").lower():
        return "English"
    return None


def build_parsed_data(
    *,
    external_id: str | None = None,
    portal_id: str | None = None,
    title: str | None = None,
    vergabestelle: str | None = None,
    cpv_code: str | None = None,
    volumen_eur: Any = None,
    deadline: Any = None,
    url: str | None = None,
    raw_data: dict[str, Any] | None = None,
    parsed_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    raw = raw_data if isinstance(raw_data, dict) else {}
    existing = parsed_data if isinstance(parsed_data, dict) else {}

    cpv_codes = _dedupe(
        _as_list(existing.get("cpv_codes"))
        + _as_list(cpv_code)
        + _find_cpv_codes(raw)
    )
    buyer = _text(existing.get("buyer")) or vergabestelle or _find_first(
        raw,
        {"buyer", "vergabestelle", "auftraggeber", "contracting_authority", "organisation_name_buyer", "organisation-name-buyer"},
    )
    contract_value = _number(
        existing.get("contract_value_eur")
        or existing.get("volumen_eur")
        or volumen_eur
        or _find_first(raw, {"contract_value", "contract_value_eur", "estimated_value", "estimated-value", "value", "volumen_eur", "auftragswert"})
    )
    parsed_deadline = _deadline(
        existing.get("deadline")
        or deadline
        or _find_first(raw, {"deadline", "submission_deadline", "date_limit", "receipt_deadline", "angebotsfrist"})
    )
    description = (
        _text(existing.get("description"))
        or _find_first(raw, {"description", "short_description", "detail_text", "BT-24-Lot", "BT24Lot", "summary"})
    )
    region = _text(existing.get("region")) or _find_first(
        raw,
        {"region", "regions", "country", "location", "place_of_performance", "place", "erfuellungsort", "erfüllungsort"},
    )
    location = _text(existing.get("location")) or region

    return {
        "external_id": external_id,
        "portal_id": portal_id,
        "title": title,
        "buyer": buyer or None,
        "description": description or None,
        "cpv_codes": cpv_codes,
        "deadline": parsed_deadline,
        "contract_value_eur": contract_value,
        "location": location or None,
        "region": region or None,
        "required_certifications": _dedupe(
            _as_list(existing.get("required_certifications") or existing.get("required_certificates"))
            + _find_all(raw, {"required_certifications", "required_certificates", "certifications", "certificates"})
        ),
        "award_criteria": _dedupe(_as_list(existing.get("award_criteria")) + _find_all(raw, {"award_criteria", "awardcriterion", "criteria"})),
        "submission_requirements": _dedupe(
            _as_list(existing.get("submission_requirements")) + _find_all(raw, {"submission_requirements", "submission", "requirements"})
        ),
        "language": _language(portal_id, raw, url, existing.get("language") or existing.get("languages")),
    }


def build_parsed_data_for_tender(tender: Any) -> dict[str, Any]:
    return build_parsed_data(
        external_id=getattr(tender, "external_id", None),
        portal_id=getattr(tender, "portal_id", None),
        title=getattr(tender, "title", None),
        vergabestelle=getattr(tender, "vergabestelle", None),
        cpv_code=getattr(tender, "cpv_code", None),
        volumen_eur=getattr(tender, "volumen_eur", None),
        deadline=getattr(tender, "deadline", None),
        url=getattr(tender, "url", None),
        raw_data=getattr(tender, "raw_data", None),
        parsed_data=getattr(tender, "parsed_data", None),
    )
