from pathlib import Path
import os
import sys
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.scraper import _enrich_existing_tender
from app.services.tender_enrichment import extract_structured_hints, html_to_text
from app.services.tender_parser import build_parsed_data


def test_extract_structured_hints_from_german_detail_page():
    text = html_to_text(
        """
        <html><body>
        <h1>Entwicklung einer modularen Leitstellensoftware</h1>
        <p>Auftraggeber: Otto-von-Guericke-Universitaet Magdeburg</p>
        <p>CPV: 72200000 Dienstleistungen in der Softwareentwicklung</p>
        <p>Geschätzter Wert: 120.000,00 EUR</p>
        <p>Erfüllungsort: Magdeburg, Deutschland</p>
        <p>Angebotsfrist: 31.05.2026 12:00</p>
        </body></html>
        """
    )

    hints = extract_structured_hints(text, portal_id="ted", url="https://ted.europa.eu/de/notice")

    assert hints["cpv_codes"] == ["72200000"]
    assert hints["contract_value_eur"] == 120000.0
    assert hints["deadline"] == "2026-05-31T12:00:00+00:00"
    assert "Magdeburg" in hints["location"]
    assert hints["language"] == "German"


def test_parser_uses_enrichment_block_as_structured_tender_data():
    parsed = build_parsed_data(
        external_id="TED-1",
        portal_id="ted",
        title="Software tender",
        raw_data={
            "enrichment": {
                "buyer": "University",
                "cpv_codes": ["72200000"],
                "contract_value_eur": 120000,
                "deadline": "2026-05-31T12:00:00+00:00",
                "location": "Magdeburg, Germany",
                "language": "German",
            }
        },
    )

    assert parsed["buyer"] == "University"
    assert parsed["cpv_codes"] == ["72200000"]
    assert parsed["contract_value_eur"] == 120000.0
    assert parsed["deadline"] == "2026-05-31T12:00:00+00:00"
    assert parsed["location"] == "Magdeburg, Germany"
    assert parsed["language"] == "German"


def test_existing_tender_is_backfilled_instead_of_skipped():
    existing = SimpleNamespace(
        external_id="TED-1",
        portal_id="ted",
        title="Software tender",
        vergabestelle=None,
        cpv_code=None,
        volumen_eur=None,
        deadline=None,
        url="https://example.test/notice",
        raw_data={},
        parsed_data={},
    )
    incoming = SimpleNamespace(
        vergabestelle="University",
        cpv_code="72200000",
        volumen_eur=120000,
        deadline=None,
        url="https://example.test/notice",
        raw_data={
            "enrichment": {
                "buyer": "University",
                "cpv_codes": ["72200000"],
                "contract_value_eur": 120000,
                "language": "German",
            }
        },
    )

    assert _enrich_existing_tender(existing, incoming) is True
    assert existing.vergabestelle == "University"
    assert existing.cpv_code == "72200000"
    assert existing.volumen_eur == 120000
    assert existing.parsed_data["cpv_codes"] == ["72200000"]
    assert existing.parsed_data["contract_value_eur"] == 120000.0
