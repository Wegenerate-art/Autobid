from decimal import Decimal
from datetime import datetime, timezone
from typing import Any

from app.services.business_profile import (
    business_certifications,
    business_cpv_expertise,
    business_no_bid_rules,
    business_served_regions,
)


RECOMMENDATION_RANK = {"SKIP": 0, "CONSIDER": 1, "PURSUE": 2}
DEFAULT_SUPPORTED_LANGUAGES = {"english", "german", "en", "eng", "de", "deu"}
MIN_DEADLINE_DAYS = 7

LANGUAGE_ALIASES = {
    "en": "english",
    "eng": "english",
    "english": "english",
    "de": "german",
    "deu": "german",
    "ger": "german",
    "german": "german",
    "deutsch": "german",
    "fr": "french",
    "fra": "french",
    "fre": "french",
    "french": "french",
    "francais": "french",
    "français": "french",
    "es": "spanish",
    "spa": "spanish",
    "spanish": "spanish",
}


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, dict):
        return [str(item).strip() for item in value.values() if str(item).strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return [str(value).strip()] if str(value).strip() else []


def _number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _lower_set(values: list[str]) -> set[str]:
    return {value.lower() for value in values if value}


def _parsed(tender: Any) -> dict[str, Any]:
    parsed = getattr(tender, "parsed_data", None) or {}
    return parsed if isinstance(parsed, dict) else {}


def _tender_regions(tender: Any) -> list[str]:
    parsed = _parsed(tender)
    return _as_list(parsed.get("region") or parsed.get("regions") or parsed.get("country") or parsed.get("location"))


def _tender_cpv_codes(tender: Any) -> list[str]:
    parsed = _parsed(tender)
    return _as_list(getattr(tender, "cpv_code", None)) + _as_list(parsed.get("cpv_codes") or parsed.get("cpv_code"))


def _required_certificates(tender: Any) -> list[str]:
    parsed = _parsed(tender)
    return _as_list(
        parsed.get("required_certificates")
        or parsed.get("required_certifications")
        or parsed.get("certificates")
        or parsed.get("certifications")
    )


def _tender_languages(tender: Any) -> list[str]:
    parsed = _parsed(tender)
    return _as_list(
        parsed.get("language")
        or parsed.get("languages")
        or parsed.get("submission_language")
        or parsed.get("notice_language")
    )


def _customer_certificates(customer: Any) -> list[str]:
    certifications = business_certifications(customer)
    names = [str(item.get("name", "")).strip() for item in certifications if isinstance(item, dict)]
    return [name for name in names if name]


def _customer_languages(customer: Any) -> list[str]:
    languages = _as_list(getattr(customer, "languages", None))
    return languages if languages else sorted(DEFAULT_SUPPORTED_LANGUAGES)


def _normalize_language(value: str) -> str:
    normalized = str(value).strip().lower()
    return LANGUAGE_ALIASES.get(normalized, normalized)


def _normalized_languages(values: list[str]) -> set[str]:
    return {_normalize_language(value) for value in values if str(value).strip()}


def _tender_text(tender: Any) -> str:
    parsed = _parsed(tender)
    values = [
        getattr(tender, "title", None),
        getattr(tender, "vergabestelle", None),
        getattr(tender, "cpv_code", None),
        parsed.get("title"),
        parsed.get("buyer"),
        parsed.get("description"),
        parsed.get("location"),
        parsed.get("region"),
        parsed.get("language"),
        " ".join(_as_list(parsed.get("cpv_codes"))),
        " ".join(_required_certificates(tender)),
        " ".join(_as_list(parsed.get("award_criteria"))),
        " ".join(_as_list(parsed.get("submission_requirements"))),
    ]
    return " ".join(str(value) for value in values if value).lower()


def _parse_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = f"{text[:-1]}+00:00"
        try:
            parsed = datetime.fromisoformat(text)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _cpv_matches(customer_codes: list[str], tender_codes: list[str]) -> bool:
    if not tender_codes:
        return False
    for tender_code in tender_codes:
        normalized_tender = "".join(ch for ch in str(tender_code) if ch.isdigit())
        if not normalized_tender:
            continue
        for code in customer_codes:
            normalized_customer = "".join(ch for ch in str(code) if ch.isdigit())
            if normalized_customer and normalized_tender.startswith(normalized_customer[:4]):
                return True
    return False


def _no_bid_rule_matches(rule: dict[str, Any], tender: Any) -> bool:
    rule_type = str(rule.get("rule_type") or rule.get("type") or "").strip().lower()
    value = str(rule.get("value") or "").strip().lower()
    if not rule_type or not value:
        return False

    if rule_type in {"buyer", "authority", "vergabestelle", "procuring_entity"}:
        return value in str(getattr(tender, "vergabestelle", "") or _parsed(tender).get("buyer", "")).lower()
    if rule_type in {"region", "location", "country"}:
        return any(value in region.lower() for region in _tender_regions(tender))
    if rule_type == "cpv":
        return any(value in str(code).lower() for code in _tender_cpv_codes(tender))
    if rule_type == "language":
        return any(_normalize_language(value) == _normalize_language(language) for language in _tender_languages(tender))
    if rule_type in {"keyword", "title", "description", "tender"}:
        return value in _tender_text(tender)
    return value in _tender_text(tender)


def _recommendation(score: int, eligible: bool, confidence: int) -> str:
    if not eligible or score < 50:
        return "SKIP"
    if score < 75 or confidence < 70:
        return "CONSIDER"
    return "PURSUE"


def stricter_recommendation(left: str, right: str) -> str:
    return left if RECOMMENDATION_RANK.get(left, 0) <= RECOMMENDATION_RANK.get(right, 0) else right


def assess_tender_qualification(customer: Any, tender: Any) -> dict[str, Any]:
    """Deterministic business fit check used before asking AI for judgement."""
    score = 100
    confidence = 100
    eligible = True
    missing_requirements: list[str] = []
    qualification_gaps: list[str] = []
    evidence: list[str] = []

    customer_cpv_codes = [
        str(item.get("code", "")).strip()
        for item in business_cpv_expertise(customer)
        if isinstance(item, dict) and str(item.get("code", "")).strip()
    ]
    tender_cpv_codes = _tender_cpv_codes(tender)
    if not customer_cpv_codes:
        eligible = False
        score -= 50
        qualification_gaps.append("Business profile has no CPV expertise configured.")
    elif not tender_cpv_codes:
        score -= 20
        confidence -= 20
        missing_requirements.append("Tender CPV code is missing, so expertise match is uncertain.")
    elif _cpv_matches(customer_cpv_codes, tender_cpv_codes):
        evidence.append(f"CPV {', '.join(tender_cpv_codes)} matches configured business expertise.")
    else:
        eligible = False
        score -= 60
        qualification_gaps.append(f"Tender CPV {', '.join(tender_cpv_codes)} does not match configured business expertise.")

    parsed = _parsed(tender)
    tender_volume = _number(getattr(tender, "volumen_eur", None) or parsed.get("contract_value_eur") or parsed.get("volumen_eur"))
    min_volume = _number(getattr(customer, "min_volume_eur", None))
    max_volume = _number(getattr(customer, "max_volume_eur", None))
    if tender_volume is None:
        score -= 10
        confidence -= 15
        missing_requirements.append("Tender contract value is missing.")
    else:
        if min_volume is not None and tender_volume < min_volume:
            eligible = False
            score -= 40
            qualification_gaps.append("Tender value is below the business minimum contract size.")
        if max_volume is not None and tender_volume > max_volume:
            eligible = False
            score -= 40
            qualification_gaps.append("Tender value is above the business maximum contract size.")
        if (min_volume is None or tender_volume >= min_volume) and (max_volume is None or tender_volume <= max_volume):
            evidence.append("Tender value is within configured business contract range.")

    regions = _tender_regions(tender)
    business_regions = [region.lower() for region in business_served_regions(customer)]
    if not regions:
        confidence -= 10
        missing_requirements.append("Tender region/location is missing.")
    elif business_regions and any(
        region.lower() in business_region or business_region in region.lower()
        for region in regions
        for business_region in business_regions
    ):
        evidence.append("Tender region matches the configured business region.")
    else:
        score -= 25
        eligible = False
        qualification_gaps.append("Tender region does not clearly match the business region.")

    required_certificates = _required_certificates(tender)
    customer_certificates = _customer_certificates(customer)
    missing_certificates = sorted(_lower_set(required_certificates) - _lower_set(customer_certificates))
    if missing_certificates:
        eligible = False
        score -= 50
        qualification_gaps.append(f"Missing required certificates: {', '.join(missing_certificates)}.")
    elif required_certificates:
        evidence.append("Required certificates are present in the business profile.")

    tender_languages = _tender_languages(tender)
    customer_languages = _customer_languages(customer)
    if not tender_languages:
        score -= 5
        confidence -= 10
        missing_requirements.append("Tender language is missing.")
    else:
        normalized_tender_languages = _normalized_languages(tender_languages)
        normalized_customer_languages = _normalized_languages(customer_languages)
        unsupported_languages = sorted(normalized_tender_languages - normalized_customer_languages)
        if unsupported_languages:
            eligible = False
            score -= 50
            qualification_gaps.append(f"Unsupported tender language: {', '.join(unsupported_languages)}.")
        else:
            evidence.append("Tender language is supported by the business profile.")

    deadline = _parse_datetime(getattr(tender, "deadline", None) or _parsed(tender).get("deadline"))
    if deadline is None:
        score -= 5
        confidence -= 10
        missing_requirements.append("Tender deadline is missing.")
    else:
        now = datetime.now(timezone.utc)
        days_until_deadline = (deadline.astimezone(timezone.utc) - now).total_seconds() / 86400
        if days_until_deadline < MIN_DEADLINE_DAYS:
            eligible = False
            score -= 50
            qualification_gaps.append(f"Tender deadline is less than {MIN_DEADLINE_DAYS} days away.")
        else:
            evidence.append("Tender deadline leaves enough preparation time.")

    matched_no_bid_rules = [
        rule for rule in business_no_bid_rules(customer)
        if isinstance(rule, dict) and _no_bid_rule_matches(rule, tender)
    ]
    for rule in matched_no_bid_rules:
        eligible = False
        score -= 60
        rule_type = str(rule.get("rule_type") or rule.get("type") or "rule").strip()
        value = str(rule.get("value") or "").strip()
        reason = str(rule.get("reason") or "").strip()
        qualification_gaps.append(
            f"No-bid rule matched ({rule_type}: {value}).{f' Reason: {reason}.' if reason else ''}"
        )

    score = max(0, min(100, score))
    confidence = max(0, min(100, confidence))
    recommendation = _recommendation(score, eligible, confidence)

    return {
        "eligible": eligible,
        "fit_score": score,
        "confidence": confidence,
        "recommendation": recommendation,
        "missing_requirements": missing_requirements,
        "qualification_gaps": qualification_gaps,
        "evidence": evidence,
    }
