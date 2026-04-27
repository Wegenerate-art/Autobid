from pathlib import Path
import os
import sys

import pytest
from fastapi import HTTPException

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api.ai import validate_analysis_payload
from app.services import documents


def test_validate_analysis_payload_accepts_complete_payload():
    result = validate_analysis_payload(
        {
            "match_score": "87",
            "summary": "Good fit.",
            "recommendation": "PURSUE",
            "reasoning": "The CPV code and region match.",
        }
    )
    assert result["match_score"] == 87
    assert result["recommendation"] == "PURSUE"


def test_validate_analysis_payload_rejects_bad_score():
    with pytest.raises(HTTPException):
        validate_analysis_payload(
            {
                "match_score": 101,
                "summary": "Bad score.",
                "recommendation": "SKIP",
                "reasoning": "Out of range.",
            }
        )


def test_write_bid_docx_creates_document(tmp_path):
    documents.BID_OUTPUT_DIR = Path(tmp_path)
    path, filename = documents.write_bid_docx(
        bid_id=__import__("uuid").uuid4(),
        tender_title="Test Tender",
        customer_name="Demo GmbH",
        bid_text="Executive Summary\nWe can deliver this project.",
    )
    assert filename.endswith(".docx")
    assert Path(path).exists()
