from typing import Any


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, set):
        return list(value)
    if isinstance(value, dict):
        return list(value.values())
    return [value]


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _dict_list(value: Any, fallback_key: str) -> list[dict[str, Any]]:
    items = []
    for item in _as_list(value):
        if isinstance(item, dict):
            items.append(item)
        elif _text(item):
            items.append({fallback_key: _text(item)})
    return items


def business_certifications(business: Any) -> list[dict[str, Any]]:
    certifications = getattr(business, "certifications", None)
    if certifications:
        return _dict_list(certifications, "name")
    return _dict_list(getattr(business, "zertifikate", None), "name")


def business_past_projects(business: Any) -> list[dict[str, Any]]:
    projects = getattr(business, "past_projects", None)
    if projects:
        return _dict_list(projects, "title")
    return _dict_list(getattr(business, "referenzen", None), "title")


def business_served_regions(business: Any) -> list[str]:
    served_regions = [_text(item) for item in _as_list(getattr(business, "served_regions", None)) if _text(item)]
    if served_regions:
        return served_regions
    region = _text(getattr(business, "region", None))
    return [region] if region else []


def business_cpv_expertise(business: Any) -> list[dict[str, Any]]:
    expertise = getattr(business, "cpv_expertise", None)
    if expertise:
        return _dict_list(expertise, "code")
    return [
        {
            "code": _text(code),
            "confidence": "medium",
            "experience_level": "configured",
            "verification_status": "assumed_unverified",
        }
        for code in _as_list(getattr(business, "cpv_codes", None))
        if _text(code)
    ]


def business_languages(business: Any) -> list[str]:
    return [_text(item) for item in _as_list(getattr(business, "languages", None)) if _text(item)]


def business_required_licenses(business: Any) -> list[dict[str, Any]]:
    return _dict_list(getattr(business, "required_licenses", None), "name")


def business_no_bid_rules(business: Any) -> list[dict[str, Any]]:
    return _dict_list(getattr(business, "no_bid_rules", None), "rule_type")


def _format_list(values: list[str]) -> str:
    return ", ".join(values) if values else "not specified"


def _format_certifications(items: list[dict[str, Any]]) -> str:
    if not items:
        return "not specified"
    lines = []
    for item in items:
        detail = _text(item.get("name"))
        extras = []
        if _text(item.get("issuer")):
            extras.append(f"issuer: {_text(item.get('issuer'))}")
        if _text(item.get("valid_until")):
            extras.append(f"valid until: {_text(item.get('valid_until'))}")
        if _text(item.get("notes")):
            extras.append(f"notes: {_text(item.get('notes'))}")
        lines.append(f"- {detail}{' (' + '; '.join(extras) + ')' if extras else ''}")
    return "\n".join(lines)


def _format_projects(items: list[dict[str, Any]]) -> str:
    if not items:
        return "not specified"
    lines = []
    for item in items:
        title = _text(item.get("title"))
        extras = []
        for key, label in (
            ("client", "client"),
            ("sector", "sector"),
            ("region", "region"),
            ("value_eur", "value EUR"),
            ("year", "year"),
            ("summary", "summary"),
        ):
            if _text(item.get(key)):
                extras.append(f"{label}: {_text(item.get(key))}")
        cpv_codes = _format_list([_text(code) for code in _as_list(item.get("cpv_codes")) if _text(code)])
        if cpv_codes != "not specified":
            extras.append(f"CPV: {cpv_codes}")
        lines.append(f"- {title}{' (' + '; '.join(extras) + ')' if extras else ''}")
    return "\n".join(lines)


def _format_cpv(items: list[dict[str, Any]]) -> str:
    if not items:
        return "not specified"
    lines = []
    for item in items:
        status = _text(item.get("verification_status"))
        status_label = "assumed / not verified" if status == "assumed_unverified" else (status or "verified status not specified")
        details = [
            f"confidence: {_text(item.get('confidence')) or 'not specified'}",
            f"experience: {_text(item.get('experience_level')) or 'not specified'}",
            f"verification: {status_label}",
        ]
        if _text(item.get("project_count")):
            details.append(f"projects: {_text(item.get('project_count'))}")
        if _text(item.get("label")):
            details.append(f"label: {_text(item.get('label'))}")
        if _text(item.get("notes")):
            details.append(f"notes: {_text(item.get('notes'))}")
        lines.append(f"- {_text(item.get('code'))} ({'; '.join(details)})")
    return "\n".join(lines)


def _format_team_capacity(value: Any) -> str:
    if not isinstance(value, dict) or not any(_text(item) for item in value.values()):
        return "not specified"
    details = []
    for key, label in (
        ("team_size", "team size"),
        ("available_fte", "available FTE"),
        ("max_parallel_bids", "max parallel bids"),
        ("delivery_capacity_notes", "notes"),
    ):
        if _text(value.get(key)):
            details.append(f"{label}: {_text(value.get(key))}")
    return "; ".join(details) if details else "not specified"


def _format_licenses(items: list[dict[str, Any]]) -> str:
    if not items:
        return "not specified"
    lines = []
    for item in items:
        extras = []
        for key, label in (("jurisdiction", "jurisdiction"), ("valid_until", "valid until"), ("notes", "notes")):
            if _text(item.get(key)):
                extras.append(f"{label}: {_text(item.get(key))}")
        lines.append(f"- {_text(item.get('name'))}{' (' + '; '.join(extras) + ')' if extras else ''}")
    return "\n".join(lines)


def _format_no_bid_rules(items: list[dict[str, Any]]) -> str:
    if not items:
        return "not specified"
    lines = []
    for item in items:
        details = []
        for key, label in (("value", "value"), ("reason", "reason")):
            if _text(item.get(key)):
                details.append(f"{label}: {_text(item.get(key))}")
        lines.append(f"- {_text(item.get('rule_type'))}{' (' + '; '.join(details) + ')' if details else ''}")
    return "\n".join(lines)


def format_business_profile_for_prompt(business: Any) -> str:
    return f"""Business profile:
- Name: {_text(getattr(business, "name", None)) or "not specified"}
- Sector: {_text(getattr(business, "branche", None)) or "not specified"}
- Primary region: {_text(getattr(business, "region", None)) or "not specified"}
- Served regions: {_format_list(business_served_regions(business))}
- Languages: {_format_list(business_languages(business))}
- Hourly rate: EUR {_text(getattr(business, "stundensatz_eur", None)) or "not specified"}
- Target margin: {_text(getattr(business, "marge_prozent", None)) or "not specified"}%
- Contract size range: EUR {_text(getattr(business, "min_volume_eur", None)) or "not specified"} to {_text(getattr(business, "max_volume_eur", None)) or "not specified"}
- Tone: {_text(getattr(business, "tonalitaet", None)) or "not specified"}
- Team capacity: {_format_team_capacity(getattr(business, "team_capacity", None))}
- Certifications:
{_format_certifications(business_certifications(business))}
- Past projects / references:
{_format_projects(business_past_projects(business))}
- CPV expertise:
{_format_cpv(business_cpv_expertise(business))}
- Required licenses:
{_format_licenses(business_required_licenses(business))}
- Exclusions / no-bid rules:
{_format_no_bid_rules(business_no_bid_rules(business))}"""
