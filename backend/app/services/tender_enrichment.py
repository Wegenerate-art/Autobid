from __future__ import annotations

from html import unescape
import re
from typing import Any


CPV_RE = re.compile(r"\b\d{8}(?:-\d)?\b")
SCRIPT_STYLE_RE = re.compile(r"<(script|style|noscript)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")

DATE_DMY_RE = re.compile(
    r"\b(?P<day>\d{1,2})[./-](?P<month>\d{1,2})[./-](?P<year>\d{2,4})"
    r"(?:\s*(?:um|at)?\s*(?P<hour>\d{1,2})[:.](?P<minute>\d{2}))?\b",
    re.IGNORECASE,
)
DATE_YMD_RE = re.compile(
    r"\b(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})"
    r"(?:[ T](?P<hour>\d{1,2}):(?P<minute>\d{2}))?\b",
    re.IGNORECASE,
)
MONEY_RE = re.compile(
    r"(?:(?:EUR|Euro|€)\s*)?(?P<amount>\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})?|\d+(?:\.\d{2})?)\s*(?:EUR|Euro|€)",
    re.IGNORECASE,
)

BUYER_LABELS = (
    "auftraggeber",
    "vergabestelle",
    "contracting authority",
    "buyer",
    "organisation name",
)
LOCATION_LABELS = (
    "erfuellungsort",
    "erfüllungsort",
    "ausführungsort",
    "ausfuehrungsort",
    "ort der leistung",
    "place of performance",
    "location",
)
DEADLINE_LABELS = (
    "angebotsfrist",
    "teilnahmeantragsfrist",
    "bewerbungsfrist",
    "einreichungsfrist",
    "submission deadline",
    "deadline",
    "receipt deadline",
)
VALUE_LABELS = (
    "auftragswert",
    "geschätzter wert",
    "geschaetzter wert",
    "estimated value",
    "contract value",
    "value",
)


def html_to_text(html: str | None) -> str:
    if not html:
        return ""
    text = SCRIPT_STYLE_RE.sub(" ", html)
    text = TAG_RE.sub(" ", text)
    text = unescape(text)
    return WHITESPACE_RE.sub(" ", text).strip()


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


def _normalize_amount(value: str | None) -> float | None:
    if not value:
        return None
    text = value.strip().replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def _normalize_date(match: re.Match[str] | None) -> str | None:
    if not match:
        return None
    year = int(match.group("year"))
    if year < 100:
        year += 2000
    month = int(match.group("month"))
    day = int(match.group("day"))
    hour = int(match.group("hour") or 23)
    minute = int(match.group("minute") or 59)
    if not (1 <= month <= 12 and 1 <= day <= 31 and 0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00+00:00"


def _first_date(text: str) -> str | None:
    return _normalize_date(DATE_YMD_RE.search(text)) or _normalize_date(DATE_DMY_RE.search(text))


def _find_label_value(text: str, labels: tuple[str, ...], max_chars: int = 180) -> str:
    if not text:
        return ""
    alternates = "|".join(re.escape(label) for label in labels)
    pattern = re.compile(rf"(?:{alternates})\s*[:\-]?\s*(?P<value>.{{1,{max_chars}}})", re.IGNORECASE)
    match = pattern.search(text)
    if not match:
        return ""
    value = match.group("value").strip(" :-")
    stop_words = BUYER_LABELS + LOCATION_LABELS + DEADLINE_LABELS + VALUE_LABELS
    for stop in stop_words:
        stop_index = value.lower().find(f" {stop.lower()}")
        if stop_index > 0:
            value = value[:stop_index]
    return value.strip(" ,;:-")


def _find_labeled_date(text: str) -> str | None:
    fragment = _find_label_value(text, DEADLINE_LABELS, max_chars=120)
    return _first_date(fragment) or _first_date(text)


def _find_labeled_value(text: str) -> float | None:
    fragment = _find_label_value(text, VALUE_LABELS, max_chars=160)
    match = MONEY_RE.search(fragment) or MONEY_RE.search(text)
    return _normalize_amount(match.group("amount")) if match else None


def _language_hint(text: str, portal_id: str | None, url: str | None) -> str | None:
    lower_url = (url or "").lower()
    lower_text = text.lower()
    if (portal_id or "").lower() == "bund":
        return "German"
    if "deu" in lower_url or "/de/" in lower_url or any(word in lower_text for word in ("auftraggeber", "vergabestelle", "angebotsfrist")):
        return "German"
    if "eng" in lower_url or "/en/" in lower_url:
        return "English"
    return None


def extract_structured_hints(text: str | None, *, portal_id: str | None = None, url: str | None = None) -> dict[str, Any]:
    clean_text = WHITESPACE_RE.sub(" ", text or "").strip()
    if not clean_text:
        return {}

    cpv_codes = _dedupe(match.group(0) for match in CPV_RE.finditer(clean_text))
    buyer = _find_label_value(clean_text, BUYER_LABELS)
    location = _find_label_value(clean_text, LOCATION_LABELS)
    contract_value = _find_labeled_value(clean_text)
    deadline = _find_labeled_date(clean_text)
    language = _language_hint(clean_text, portal_id, url)

    hints: dict[str, Any] = {
        "description": clean_text[:2500],
        "source_enriched": True,
    }
    if cpv_codes:
        hints["cpv_codes"] = cpv_codes
    if buyer:
        hints["buyer"] = buyer
    if location:
        hints["location"] = location
        hints["region"] = location
    elif "deutschland" in clean_text.lower() or "germany" in clean_text.lower():
        hints["region"] = "Germany"
    if contract_value is not None:
        hints["contract_value_eur"] = contract_value
    if deadline:
        hints["deadline"] = deadline
    if language:
        hints["language"] = language
    return hints
