from pathlib import Path
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.api import businesses as business_api
from app.api import customers as customer_api
from app.api import ai as ai_api
from app.api import adk as adk_api
from app.api import bid as bid_api
from app.api import master as master_api
from app.api import scraper as scraper_api
from app.api import submissions as submissions_api
from app.api import tenders as tender_api
from app.api.ai import validate_analysis_payload
from app import models
from app.adk import workflows
from app.services import documents
from app.services import bids as bid_service
from app.services.business_profile import business_cpv_expertise, format_business_profile_for_prompt
from app.services.qualification import assess_tender_qualification, stricter_recommendation
from app.services.tender_parser import build_parsed_data


@pytest.fixture(autouse=True)
def reset_runtime_settings_cache():
    from app.config import reset_settings_cache

    reset_settings_cache()
    yield
    reset_settings_cache()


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


def test_legacy_customer_routes_return_gone():
    with pytest.raises(HTTPException) as list_exc:
        customer_api.get_customers()
    with pytest.raises(HTTPException) as create_exc:
        customer_api.create_customer(
            customer_api.CustomerCreate(name="Legacy GmbH", branche="IT", region="Germany")
        )
    with pytest.raises(HTTPException) as get_exc:
        customer_api.get_customer(uuid4())
    with pytest.raises(HTTPException) as update_exc:
        customer_api.update_customer(
            uuid4(),
            customer_api.CustomerUpdate(name="Legacy GmbH", branche="IT", region="Germany"),
        )

    assert {list_exc.value.status_code, create_exc.value.status_code, get_exc.value.status_code, update_exc.value.status_code} == {410}


def test_ted_raw_data_is_normalized_into_parsed_tender_data():
    parsed = build_parsed_data(
        external_id="TED-1",
        portal_id="ted",
        title="Fallback title",
        vergabestelle="City Office",
        cpv_code="72200000",
        url="https://ted.europa.eu/en/notice/-/detail/1",
        raw_data={
            "BT-24-Lot": {"eng": ["Build a secure citizen portal."]},
            "classification-cpv": "72200000",
            "required_certifications": ["ISO 27001"],
            "region": "Germany",
        },
    )

    assert parsed["description"] == "Build a secure citizen portal."
    assert parsed["cpv_codes"] == ["72200000"]
    assert parsed["required_certifications"] == ["ISO 27001"]
    assert parsed["region"] == "Germany"
    assert parsed["language"] == "English"


def test_bund_raw_data_is_normalized_into_parsed_tender_data():
    parsed = build_parsed_data(
        external_id="BUND-1",
        portal_id="bund",
        title="Bund tender",
        raw_data={
            "description": "Lieferung von Softwareentwicklung",
            "link": "https://service.bund.de/example",
        },
    )

    assert parsed["description"] == "Lieferung von Softwareentwicklung"
    assert parsed["language"] == "German"


def test_dummy_it_business_qualifies_for_it_tender():
    customer = SimpleNamespace(
        branche="IT & Digital Services",
        region="Germany",
        cpv_codes=["72000000", "72200000"],
        min_volume_eur=50_000,
        max_volume_eur=500_000,
        zertifikate=["ISO 27001"],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=120_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={
            "region": "Germany",
            "required_certifications": ["ISO 27001"],
            "language": "English",
        },
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is True
    assert result["recommendation"] == "PURSUE"
    assert result["fit_score"] >= 75
    assert not result["qualification_gaps"]


def test_dummy_unrelated_business_is_told_to_skip_it_tender():
    customer = SimpleNamespace(
        branche="Catering",
        region="France",
        cpv_codes=["55000000"],
        min_volume_eur=10_000,
        max_volume_eur=80_000,
        zertifikate=[],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=120_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={
            "region": "Germany",
            "required_certifications": ["ISO 27001"],
            "language": "English",
        },
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert result["fit_score"] < 50
    assert result["qualification_gaps"]


def test_tender_below_minimum_contract_size_is_hard_skip():
    business = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=200_000,
        max_volume_eur=500_000,
        zertifikate=[],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={"region": "Germany", "language": "German"},
    )

    result = assess_tender_qualification(business, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert any("below the business minimum" in gap for gap in result["qualification_gaps"])


def test_matching_no_bid_rule_is_hard_skip():
    business = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=[],
        no_bid_rules=[{"rule_type": "buyer", "value": "Excluded Buyer", "reason": "Compliance hold"}],
    )
    tender = SimpleNamespace(
        title="IT tender",
        vergabestelle="Excluded Buyer GmbH",
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={"region": "Germany", "language": "German"},
    )

    result = assess_tender_qualification(business, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert any("No-bid rule matched" in gap and "Compliance hold" in gap for gap in result["qualification_gaps"])


def test_qualification_recommendation_overrides_overconfident_ai_recommendation():
    assert stricter_recommendation("SKIP", "PURSUE") == "SKIP"
    assert stricter_recommendation("CONSIDER", "PURSUE") == "CONSIDER"
    assert stricter_recommendation("PURSUE", "CONSIDER") == "CONSIDER"


def test_missing_required_certificate_is_hard_skip():
    customer = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=["ISO 9001"],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={
            "region": "Germany",
            "required_certifications": ["ISO 27001"],
            "language": "English",
        },
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert any("Missing required certificates" in gap for gap in result["qualification_gaps"])


def test_unsupported_language_is_hard_skip():
    customer = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=[],
        languages=["English", "German"],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={"region": "Germany", "language": "French"},
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert any("Unsupported tender language" in gap for gap in result["qualification_gaps"])


def test_deadline_less_than_seven_days_is_hard_skip():
    customer = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=[],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=3),
        parsed_data={"region": "Germany", "language": "German"},
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is False
    assert result["recommendation"] == "SKIP"
    assert any("less than 7 days" in gap for gap in result["qualification_gaps"])


def test_missing_language_and_deadline_lower_confidence_without_forcing_skip():
    customer = SimpleNamespace(
        region="Germany",
        cpv_codes=["72200000"],
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=[],
    )
    tender = SimpleNamespace(
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=None,
        parsed_data={"region": "Germany"},
    )

    result = assess_tender_qualification(customer, tender)

    assert result["eligible"] is True
    assert result["recommendation"] != "SKIP"
    assert result["confidence"] < 100
    assert "Tender language is missing." in result["missing_requirements"]
    assert "Tender deadline is missing." in result["missing_requirements"]


class FakeQuery:
    def __init__(self, db, model):
        self.db = db
        self.model = model
        self.filtered = False

    def filter(self, *args):
        self.filtered = True
        return self

    def order_by(self, *args):
        return self

    def all(self):
        if self.model is models.Tender:
            return self.db.tenders
        if self.model is models.Business:
            return self.db.businesses
        if self.model is models.Customer:
            return self.db.customers
        if self.model is models.TenderMatch:
            if self.filtered:
                return [
                    match for match in self.db.tender_matches
                    if match.recommendation == "PURSUE" and match.fit_score >= 75 and match.status in {"ready_for_draft", "evaluated"}
                ]
            return self.db.tender_matches
        if self.model is models.Bid:
            return self.db.bids
        return []

    def first(self):
        if self.model is models.TenderMatch:
            return None
        rows = self.all()
        return rows[0] if rows else None


class FakeSession:
    def __init__(self):
        self.tenders = []
        self.businesses = []
        self.customers = []
        self.tender_matches = []
        self.bids = []
        self.commits = 0

    def query(self, model):
        return FakeQuery(self, model)

    def add(self, item):
        if isinstance(item, models.TenderMatch):
            self.tender_matches.append(item)
        elif isinstance(item, models.Business):
            self.businesses.append(item)
        elif isinstance(item, models.Bid):
            self.bids.append(item)
        else:
            self.bids.append(item)

    def commit(self):
        self.commits += 1

    def refresh(self, item):
        if getattr(item, "id", None) is None:
            item.id = uuid4()
        return None


def test_business_crud_uses_business_model():
    db = FakeSession()
    db.customers = [SimpleNamespace(id=uuid4(), name="Legacy GmbH")]

    created = business_api.create_business(
        business_api.BusinessCreate(
            name="Business GmbH",
            branche="IT",
            region="Germany",
            cpv_codes=["72200000"],
            stundensatz_eur=100,
            marge_prozent=20,
            min_volume_eur=10_000,
            max_volume_eur=500_000,
            tonalitaet="Professional",
        ),
        db,
    )
    listed = business_api.get_businesses(db)

    assert created["name"] == "Business GmbH"
    assert created["legacy_customer_id"] is None
    assert len(db.businesses) == 1
    assert len(db.customers) == 1
    assert listed["businesses"][0]["id"] == created["id"]


def test_business_creation_requires_admin_after_bootstrap():
    from app.security import AuthContext

    business_id = uuid4()
    auth = AuthContext(user_id="user_member", session_id=None, claims={})
    membership = SimpleNamespace(business_id=business_id, actor_id="user_member", role="member")

    class MembershipQuery:
        def filter(self, *args):
            return self

        def first(self):
            return membership

        def all(self):
            return [membership]

    class MembershipSession:
        def query(self, model):
            return MembershipQuery()

    with pytest.raises(HTTPException) as exc:
        business_api.create_business(
            business_api.BusinessCreate(name="Blocked GmbH", branche="IT", region="Germany"),
            db=MembershipSession(),
            auth=auth,
        )

    assert exc.value.status_code == 403


def test_require_role_rejects_member_for_admin_action():
    from app.security import AuthContext
    from app.services.tenancy import require_role

    business_id = uuid4()
    auth = AuthContext(user_id="user_member", session_id=None, claims={})
    membership = SimpleNamespace(business_id=business_id, actor_id="user_member", role="member")

    class MembershipQuery:
        def filter(self, *args):
            return self

        def first(self):
            return membership

        def all(self):
            return [membership]

    class MembershipSession:
        def query(self, model):
            return MembershipQuery()

    with pytest.raises(HTTPException) as exc:
        require_role(MembershipSession(), auth, business_id, min_role="admin")

    assert exc.value.status_code == 404


def test_require_role_rejects_missing_business_id():
    from app.security import AuthContext
    from app.services.tenancy import require_role

    auth = AuthContext(user_id="user_owner", session_id=None, claims={})

    with pytest.raises(HTTPException) as exc:
        require_role(FakeSession(), auth, None, min_role="admin")

    assert exc.value.status_code == 404


def test_require_any_role_denies_member_for_operator_action():
    from app.security import AuthContext
    from app.services.tenancy import require_any_role

    business_id = uuid4()
    auth = AuthContext(user_id="user_member", session_id=None, claims={})
    membership = SimpleNamespace(business_id=business_id, actor_id="user_member", role="member")

    class MembershipQuery:
        def filter(self, *args):
            return self

        def first(self):
            return membership

        def all(self):
            return [membership]

    class MembershipSession:
        def query(self, model):
            return MembershipQuery()

    with pytest.raises(HTTPException) as exc:
        require_any_role(MembershipSession(), auth, min_role="admin")

    assert exc.value.status_code == 403


def test_business_profile_accepts_and_serializes_structured_qualification_data():
    db = FakeSession()

    created = business_api.create_business(
        business_api.BusinessCreate(
            name="Structured GmbH",
            branche="IT",
            region="Germany",
            cpv_codes=["72200000"],
            stundensatz_eur=120,
            marge_prozent=25,
            min_volume_eur=20_000,
            max_volume_eur=750_000,
            tonalitaet="Precise",
            certifications=[business_api.CertificationProfile(name="ISO 27001", issuer="TUV")],
            past_projects=[
                business_api.PastProjectProfile(
                    title="Secure portal",
                    client="City Office",
                    sector="Public sector",
                    region="Germany",
                    cpv_codes=["72200000"],
                    value_eur=180_000,
                    year=2025,
                    summary="Delivered a secure web portal.",
                )
            ],
            served_regions=["Germany", "Austria"],
            cpv_expertise=[
                business_api.CpvExpertiseProfile(
                    code="72200000",
                    label="Software services",
                    confidence="high",
                    experience_level="expert",
                    project_count=8,
                    verification_status="verified",
                )
            ],
            team_capacity=business_api.TeamCapacityProfile(team_size=12, available_fte=4.5, max_parallel_bids=3),
            languages=["English", "German"],
            required_licenses=[business_api.RequiredLicenseProfile(name="Trade license", jurisdiction="DE")],
            no_bid_rules=[business_api.NoBidRuleProfile(rule_type="buyer", value="Sanctioned buyer", reason="Compliance")],
        ),
        db,
    )

    assert created["certifications"][0]["name"] == "ISO 27001"
    assert created["past_projects"][0]["title"] == "Secure portal"
    assert created["served_regions"] == ["Germany", "Austria"]
    assert created["cpv_expertise"][0]["verification_status"] == "verified"
    assert created["team_capacity"]["available_fte"] == 4.5
    assert created["languages"] == ["English", "German"]
    assert created["required_licenses"][0]["name"] == "Trade license"
    assert created["no_bid_rules"][0]["reason"] == "Compliance"


def test_business_profile_validation_rejects_invalid_jsonb_shapes():
    with pytest.raises(ValidationError):
        business_api.BusinessCreate(
            name="Invalid GmbH",
            branche="IT",
            region="Germany",
            certifications=[{}],
        )

    with pytest.raises(ValidationError):
        business_api.BusinessCreate(
            name="Invalid GmbH",
            branche="IT",
            region="Germany",
            team_capacity={"team_size": -1},
        )


def test_business_profile_serializes_empty_structured_fields():
    business = SimpleNamespace(
        id=uuid4(),
        legacy_customer_id=None,
        name="Empty GmbH",
        branche="IT",
        region="Germany",
        cpv_codes=[],
        stundensatz_eur=None,
        marge_prozent=None,
        min_volume_eur=None,
        max_volume_eur=None,
        tonalitaet=None,
        certifications=None,
        past_projects=None,
        served_regions=None,
        cpv_expertise=None,
        team_capacity=None,
        languages=None,
        required_licenses=None,
        no_bid_rules=None,
        created_at=None,
    )

    serialized = business_api._serialize_business(business)

    assert serialized["certifications"] == []
    assert serialized["past_projects"] == []
    assert serialized["served_regions"] == []
    assert serialized["cpv_expertise"] == []
    assert serialized["team_capacity"] == {}
    assert serialized["languages"] == []
    assert serialized["required_licenses"] == []
    assert serialized["no_bid_rules"] == []


def test_backfill_compatible_cpv_entries_are_assumed_unverified_in_prompts():
    business = SimpleNamespace(
        name="Backfill GmbH",
        branche="IT",
        region="Germany",
        cpv_codes=["72200000"],
        stundensatz_eur=None,
        marge_prozent=None,
        min_volume_eur=None,
        max_volume_eur=None,
        tonalitaet=None,
        certifications=[],
        past_projects=[],
        served_regions=[],
        cpv_expertise=[],
        team_capacity={},
        languages=[],
        required_licenses=[],
        no_bid_rules=[],
    )

    expertise = business_cpv_expertise(business)
    prompt_profile = format_business_profile_for_prompt(business)

    assert expertise[0]["verification_status"] == "assumed_unverified"
    assert "assumed / not verified" in prompt_profile
    assert "Team capacity: not specified" in prompt_profile


def test_structured_profile_fields_are_rendered_in_bid_prompt():
    business = SimpleNamespace(
        name="Prompt GmbH",
        branche="IT",
        region="Germany",
        cpv_codes=["72200000"],
        stundensatz_eur=100,
        marge_prozent=20,
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        tonalitaet="Professional",
        certifications=[{"name": "ISO 27001", "issuer": "TUV"}],
        past_projects=[{"title": "Secure portal", "client": "City Office", "cpv_codes": ["72200000"]}],
        served_regions=["Germany", "Austria"],
        cpv_expertise=[{"code": "72200000", "confidence": "high", "experience_level": "expert", "verification_status": "verified"}],
        team_capacity={"team_size": 10, "available_fte": 3},
        languages=["English", "German"],
        required_licenses=[{"name": "Trade license"}],
        no_bid_rules=[{"rule_type": "buyer", "value": "Excluded buyer", "reason": "Compliance"}],
    )
    tender = _pursue_tender()

    prompt = bid_service.build_bid_prompt(tender, business)

    assert "ISO 27001" in prompt
    assert "Secure portal" in prompt
    assert "Germany, Austria" in prompt
    assert "confidence: high" in prompt
    assert "team size: 10" in prompt
    assert "English, German" in prompt
    assert "Trade license" in prompt
    assert "Excluded buyer" in prompt


def test_adk_evaluation_creates_match_for_each_business():
    db = FakeSession()
    db.tenders = [
        SimpleNamespace(
            id=uuid4(),
            status="new",
            cpv_code="72200000",
            volumen_eur=120_000,
            parsed_data={"region": "Germany"},
            match_score=None,
        )
    ]
    db.businesses = [
        SimpleNamespace(id=uuid4(), region="Germany", cpv_codes=["72200000"], min_volume_eur=1, max_volume_eur=500_000, zertifikate=[]),
        SimpleNamespace(id=uuid4(), region="France", cpv_codes=["55000000"], min_volume_eur=1, max_volume_eur=50_000, zertifikate=[]),
    ]

    result = workflows.evaluate_tenders(db)

    assert result["matches"] == 2
    assert len(db.tender_matches) == 2
    assert {match.recommendation for match in db.tender_matches} == {"PURSUE", "SKIP"}
    assert {match.customer_id for match in db.tender_matches} == {None}
    assert db.tenders[0].match_score >= 75


def test_business_analysis_creates_separate_match_per_business(monkeypatch):
    db = FakeSession()
    tender = SimpleNamespace(
        id=uuid4(),
        title="IT tender",
        vergabestelle="Buyer",
        url="https://example.test",
        cpv_code="72200000",
        volumen_eur=120_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={"region": "Germany", "language": "English"},
        match_score=None,
    )
    first_business = SimpleNamespace(
        id=uuid4(),
        name="First GmbH",
        branche="IT",
        region="Germany",
        cpv_codes=["72200000"],
        stundensatz_eur=100,
        marge_prozent=20,
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        tonalitaet="Professional",
        zertifikate=[],
    )
    second_business = SimpleNamespace(
        id=uuid4(),
        name="Second GmbH",
        branche="Facilities",
        region="France",
        cpv_codes=["55000000"],
        stundensatz_eur=80,
        marge_prozent=15,
        min_volume_eur=1,
        max_volume_eur=50_000,
        tonalitaet="Concise",
        zertifikate=[],
    )

    async def fake_claude(prompt, max_tokens=500, **kwargs):
        if "First GmbH" in prompt:
            return '{"match_score": 95, "summary": "Strong fit.", "recommendation": "PURSUE", "reasoning": "The business matches the tender."}'
        return '{"match_score": 30, "summary": "Weak fit.", "recommendation": "SKIP", "reasoning": "The business does not match the tender."}'

    monkeypatch.setattr(ai_api, "call_claude_text", fake_claude)

    first = asyncio.run(ai_api.analyse_tender_for_business(tender, first_business, db))
    second = asyncio.run(ai_api.analyse_tender_for_business(tender, second_business, db))

    assert first["business_id"] == str(first_business.id)
    assert second["business_id"] == str(second_business.id)
    assert "customer_id" not in first
    assert "customer" not in second
    assert len(db.tender_matches) == 2
    assert {match.business_id for match in db.tender_matches} == {first_business.id, second_business.id}
    assert {match.customer_id for match in db.tender_matches} == {None}
    assert db.tender_matches[0].qualification["analysis"]["summary"] == "Strong fit."
    assert db.tender_matches[1].qualification["analysis"]["summary"] == "Weak fit."
    assert tender.match_score == 95


def test_business_analysis_clamps_overconfident_ai_to_rule_based_consider(monkeypatch):
    db = FakeSession()
    tender = SimpleNamespace(
        id=uuid4(),
        title="Incomplete tender",
        vergabestelle="Buyer",
        url="https://example.test",
        cpv_code="72200000",
        volumen_eur=None,
        deadline=None,
        parsed_data={},
        match_score=None,
    )
    business = _pursue_business()

    async def fake_claude(prompt, max_tokens=500, **kwargs):
        return '{"match_score": 99, "summary": "Looks excellent.", "recommendation": "PURSUE", "reasoning": "The AI is optimistic."}'

    monkeypatch.setattr(ai_api, "call_claude_text", fake_claude)

    result = asyncio.run(ai_api.analyse_tender_for_business(tender, business, db))

    assert result["recommendation"] == "CONSIDER"
    assert result["match_score"] == result["qualification"]["fit_score"]
    assert db.tender_matches[0].recommendation == "CONSIDER"
    assert "Tender contract value is missing." in result["qualification"]["missing_requirements"]


def test_legacy_ai_routes_return_gone():
    with pytest.raises(HTTPException) as analysis_exc:
        asyncio.run(ai_api.analyse_tender(uuid4()))
    with pytest.raises(HTTPException) as bid_exc:
        asyncio.run(bid_api.generate_bid(uuid4()))

    assert analysis_exc.value.status_code == 410
    assert bid_exc.value.status_code == 410


def test_submission_dry_run_fails_fast_for_missing_bid():
    from app.security import AuthContext

    auth = AuthContext(user_id="user_owner", session_id=None, claims={})

    with pytest.raises(HTTPException) as exc:
        asyncio.run(submissions_api.dry_run_submission(uuid4(), db=FakeSession(), auth=auth))

    assert exc.value.status_code == 404
    assert exc.value.detail == "Bid not found"


def test_submission_approval_rejects_orphan_bid():
    from app.security import AuthContext

    bid_id = uuid4()
    db = FakeSession()
    db.bids = [SimpleNamespace(id=bid_id, business_id=None)]
    auth = AuthContext(user_id="user_owner", session_id=None, claims={})

    with pytest.raises(HTTPException) as exc:
        adk_api.approve_bid_submission(bid_id, db=db, auth=auth)

    assert exc.value.status_code == 404
    assert exc.value.detail == "Bid is not linked to a business"


def test_master_clients_requires_admin_role(monkeypatch):
    from app.security import AuthContext

    business_id = uuid4()
    auth = AuthContext(user_id="user_member", session_id=None, claims={})
    membership = SimpleNamespace(business_id=business_id, actor_id="user_member", role="member")

    class MembershipQuery:
        def filter(self, *args):
            return self

        def first(self):
            return membership

        def all(self):
            return [membership]

    class MembershipSession:
        def query(self, model):
            return MembershipQuery()

    monkeypatch.setenv("MASTER_CLIENTS_JSON", "[]")

    with pytest.raises(HTTPException) as exc:
        master_api.master_clients(db=MembershipSession(), auth=auth)

    assert exc.value.status_code == 403


def test_scraper_run_requires_admin_before_network(monkeypatch):
    from app.security import AuthContext

    business_id = uuid4()
    auth = AuthContext(user_id="user_member", session_id=None, claims={})
    membership = SimpleNamespace(business_id=business_id, actor_id="user_member", role="member")

    class MembershipQuery:
        def filter(self, *args):
            return self

        def first(self):
            return membership

        def all(self):
            return [membership]

    class MembershipSession:
        def query(self, model):
            return MembershipQuery()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(scraper_api.run_ted_scraper(db=MembershipSession(), auth=auth))

    assert exc.value.status_code == 403


def test_tenders_remain_visible_before_matches_exist():
    from app.security import AuthContext

    tender = SimpleNamespace(
        id=uuid4(),
        title="Fresh tender",
        vergabestelle="Buyer",
        status="new",
        match_score=None,
        deadline=None,
        created_at=None,
        cpv_code="72200000",
        volumen_eur=None,
        parsed_data={},
    )
    db = FakeSession()
    db.tenders = [tender]
    auth = AuthContext(user_id="user_owner", session_id=None, claims={})

    result = tender_api.get_tenders(db=db, auth=auth)

    assert result["tenders"][0]["id"] == str(tender.id)


def test_business_generate_bid_route_delegates_without_name_collision(monkeypatch):
    db = FakeSession()
    tender = _pursue_tender()
    business = _pursue_business()
    db.tenders = [tender]
    db.businesses = [business]
    captured = {}

    async def fake_generate(tender_arg, business_arg, db_arg, override_reason=None):
        captured["tender_id"] = tender_arg.id
        captured["business_id"] = business_arg.id
        captured["db"] = db_arg
        captured["override_reason"] = override_reason
        return {"bid_id": "bid-1", "business_id": str(business_arg.id)}

    monkeypatch.setattr(business_api, "generate_bid_response_for_business", fake_generate)

    result = asyncio.run(business_api.generate_bid_for_business_route(business.id, tender.id, db=db))

    assert result == {"bid_id": "bid-1", "business_id": str(business.id)}
    assert captured == {
        "tender_id": tender.id,
        "business_id": business.id,
        "db": db,
        "override_reason": None,
    }


def test_adk_draft_workflow_only_generates_for_pursue_matches(monkeypatch):
    db = FakeSession()
    tender_id = uuid4()
    business_id = uuid4()
    db.tenders = [SimpleNamespace(id=tender_id, title="IT tender", status="new")]
    db.businesses = [SimpleNamespace(id=business_id, name="Demo GmbH", legacy_customer_id=None)]
    db.tender_matches = [
        SimpleNamespace(id=uuid4(), tender_id=tender_id, business_id=business_id, customer_id=None, recommendation="PURSUE", fit_score=90, confidence=95, status="ready_for_draft"),
        SimpleNamespace(id=uuid4(), tender_id=tender_id, business_id=business_id, customer_id=None, recommendation="CONSIDER", fit_score=65, confidence=80, status="review_only"),
        SimpleNamespace(id=uuid4(), tender_id=tender_id, business_id=business_id, customer_id=None, recommendation="SKIP", fit_score=20, confidence=90, status="skipped"),
    ]
    generated = []

    async def fake_generate_bid_draft(db_arg, tender, business, status="draft"):
        generated.append((tender.id, business.id, status))
        return SimpleNamespace(id=uuid4())

    monkeypatch.setattr(workflows, "generate_bid_draft", fake_generate_bid_draft)

    result = asyncio.run(workflows.draft_bids_for_pursue_matches(db))

    assert len(result["drafted"]) == 1
    assert generated == [(tender_id, business_id, "draft")]
    assert db.tender_matches[0].status == "drafted"
    assert db.tender_matches[1].status == "review_only"
    assert db.tender_matches[2].status == "skipped"


class BidFakeSession:
    def __init__(self):
        self.added = []
        self.commits = 0

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.commits += 1

    def refresh(self, item):
        if getattr(item, "id", None) is None:
            item.id = uuid4()


def _pursue_business():
    return SimpleNamespace(
        id=uuid4(),
        legacy_customer_id=None,
        name="Demo GmbH",
        branche="IT",
        region="Germany",
        cpv_codes=["72200000"],
        stundensatz_eur=100,
        marge_prozent=20,
        tonalitaet="Professional",
        min_volume_eur=10_000,
        max_volume_eur=500_000,
        zertifikate=[],
    )


def _pursue_tender():
    return SimpleNamespace(
        id=uuid4(),
        title="IT tender",
        external_id="T-1",
        vergabestelle="Buyer",
        url="https://example.test",
        cpv_code="72200000",
        volumen_eur=100_000,
        deadline=datetime.now(timezone.utc) + timedelta(days=21),
        parsed_data={"region": "Germany", "language": "English"},
        status="new",
    )


def test_skip_bid_generation_without_override_is_blocked():
    business = _pursue_business()
    tender = _pursue_tender()
    tender.cpv_code = "55500000"

    with pytest.raises(HTTPException) as exc:
        asyncio.run(bid_service.generate_bid_draft(BidFakeSession(), tender, business))

    assert exc.value.status_code == 409
    assert exc.value.detail["recommendation"] == "SKIP"


def test_skip_bid_generation_with_override_stores_reason(monkeypatch, tmp_path):
    documents.BID_OUTPUT_DIR = Path(tmp_path)
    business = _pursue_business()
    tender = _pursue_tender()
    tender.cpv_code = "55500000"

    async def fake_claude(prompt, max_tokens=1500, **kwargs):
        return "Draft bid"

    monkeypatch.setattr(bid_service, "call_claude_text", fake_claude)
    bid = asyncio.run(
        bid_service.generate_bid_draft(
            BidFakeSession(),
            tender,
            business,
            override_reason="Strategic relationship requires a draft.",
        )
    )

    assert bid.kalkulation["recommendation"] == "SKIP"
    assert bid.kalkulation["override_used"] is True
    assert bid.kalkulation["override_reason"] == "Strategic relationship requires a draft."
    assert bid.kalkulation["qualification_snapshot"]["recommendation"] == "SKIP"


def test_pursue_bid_generation_stores_qualification_snapshot(monkeypatch, tmp_path):
    documents.BID_OUTPUT_DIR = Path(tmp_path)
    business = _pursue_business()
    tender = _pursue_tender()

    async def fake_claude(prompt, max_tokens=1500, **kwargs):
        return "Draft bid"

    monkeypatch.setattr(bid_service, "call_claude_text", fake_claude)
    bid = asyncio.run(bid_service.generate_bid_draft(BidFakeSession(), tender, business))

    assert bid.kalkulation["recommendation"] == "PURSUE"
    assert bid.kalkulation["override_used"] is False
    assert bid.kalkulation["override_reason"] is None
    assert bid.kalkulation["qualification_snapshot"]["eligible"] is True
    assert bid.business_id == business.id
    assert bid.customer_id is None


def test_resolve_business_does_not_fallback_to_legacy_customer():
    db = FakeSession()
    db.customers = [SimpleNamespace(id=uuid4(), name="Legacy GmbH")]

    with pytest.raises(HTTPException) as exc:
        bid_service.resolve_business(db, db.customers[0].id)

    assert exc.value.status_code == 404
    assert len(db.businesses) == 0


def test_production_config_rejects_local_defaults(monkeypatch):
    from app.config import validate_runtime_configuration

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AUTO_CREATE_DB_SCHEMA", "false")
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://autobid_user:autobid_pass@postgres:5432/autobid")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
    monkeypatch.setenv("CLERK_SECRET_KEY", "test-clerk")
    monkeypatch.setenv("CLERK_JWKS_URL", "https://clerk.example/.well-known/jwks.json")
    monkeypatch.setenv("CLERK_AUTHORIZED_PARTIES", "https://customer.autobid.example")
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")
    monkeypatch.setenv("DASHBOARD_BASE_URL", "http://localhost:3000")
    monkeypatch.setenv("BID_OUTPUT_DIR", "/data/bids")
    monkeypatch.setenv("TENDER_DOCUMENT_DIR", "/data/tenders")
    monkeypatch.setenv("REPAIR_PACKET_DIR", "/data/repair-packets")
    monkeypatch.setenv("RESEND_API_KEY", "test-resend")
    monkeypatch.setenv("DIGEST_FROM_EMAIL", "AutoBid <digest@example.com>")
    monkeypatch.setenv("DIGEST_TO_EMAIL", "ops@example.com")

    with pytest.raises(RuntimeError) as exc:
        validate_runtime_configuration()

    message = str(exc.value)
    assert "DATABASE_URL" in message
    assert "CORS_ORIGINS" in message
    assert "ANTHROPIC_BASE_URL" in message


def test_production_config_accepts_release_settings(monkeypatch):
    from app.config import validate_runtime_configuration

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AUTO_CREATE_DB_SCHEMA", "false")
    monkeypatch.setenv("AUTH_REQUIRED", "true")
    monkeypatch.setenv("DATABASE_URL", "postgresql://prod_user:prod_pass@postgres:5432/autobid")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://eu.api.anthropic.com")
    monkeypatch.setenv("CLERK_SECRET_KEY", "test-clerk")
    monkeypatch.setenv("CLERK_JWKS_URL", "https://clerk.example/.well-known/jwks.json")
    monkeypatch.setenv("CLERK_AUTHORIZED_PARTIES", "https://customer.autobid.example")
    monkeypatch.setenv("CORS_ORIGINS", "https://customer.autobid.example")
    monkeypatch.setenv("DASHBOARD_BASE_URL", "https://customer.autobid.example")
    monkeypatch.setenv("BID_OUTPUT_DIR", "/data/bids")
    monkeypatch.setenv("TENDER_DOCUMENT_DIR", "/data/tenders")
    monkeypatch.setenv("REPAIR_PACKET_DIR", "/data/repair-packets")
    monkeypatch.setenv("RESEND_API_KEY", "test-resend")
    monkeypatch.setenv("DIGEST_FROM_EMAIL", "AutoBid <digest@example.com>")
    monkeypatch.setenv("DIGEST_TO_EMAIL", "ops@example.com")

    validate_runtime_configuration()


def test_settings_cache_can_be_reset(monkeypatch):
    from app.config import get_settings, reset_settings_cache

    monkeypatch.setenv("ANTHROPIC_MODEL", "first-model")
    assert get_settings().anthropic_default_model == "first-model"
    monkeypatch.setenv("ANTHROPIC_MODEL", "second-model")
    assert get_settings().anthropic_default_model == "first-model"
    reset_settings_cache()
    assert get_settings().anthropic_default_model == "second-model"


def test_require_user_reuses_request_state_auth():
    from app.security import AuthContext, require_user

    context = AuthContext(user_id="user_cached", session_id="sess_cached", claims={"sub": "user_cached"})
    request = SimpleNamespace(state=SimpleNamespace(auth=context))

    assert asyncio.run(require_user(request)) is context


def test_claude_task_model_selection(monkeypatch):
    from app.services.claude import resolve_model

    monkeypatch.setenv("ANTHROPIC_MODEL", "fallback-model")
    monkeypatch.setenv("ANTHROPIC_PARSE_MODEL", "parse-model")
    monkeypatch.setenv("ANTHROPIC_MATCH_MODEL", "match-model")
    monkeypatch.setenv("ANTHROPIC_BID_MODEL", "bid-model")
    monkeypatch.setenv("ANTHROPIC_FILTER_MODEL", "filter-model")

    assert resolve_model(task="parse") == "parse-model"
    assert resolve_model(task="match") == "match-model"
    assert resolve_model(task="bid_generation") == "bid-model"
    assert resolve_model(task="filter") == "filter-model"
    assert resolve_model(task="unknown") == "fallback-model"
    assert resolve_model(task="match", model="explicit-model") == "explicit-model"


def test_prompt_templates_render_business_context():
    from app.services.prompts import render_prompt

    prompt = render_prompt(
        "analyse_tender.md",
        business_name="Example GmbH",
        business_sector="IT",
        business_region="Berlin",
        business_profile="Profile text",
        tender_title="Cloud platform",
        tender_buyer="City",
        tender_cpv_code="72200000",
        tender_url="https://example.test",
        structured_tender_json="{}",
        qualification_json="{}",
    )

    assert "Example GmbH" in prompt
    assert "Cloud platform" in prompt
    assert '"match_score"' in prompt


def test_domain_audit_event_records_ids():
    from app.services.audit import add_domain_event

    class AuditSession:
        def __init__(self):
            self.items = []
            self.committed = False

        def add(self, item):
            self.items.append(item)

        def commit(self):
            self.committed = True

        def rollback(self):
            raise AssertionError("rollback should not be called")

    db = AuditSession()
    auth = SimpleNamespace(user_id="user_123", session_id="sess_123")

    add_domain_event(
        db,
        action="bid_generated",
        auth=auth,
        metadata={"bid_id": "bid-1", "tender_id": "tender-1", "override_used": True},
    )

    assert db.committed is True
    assert db.items[0].actor_id == "user_123"
    assert db.items[0].action == "bid_generated"
    assert db.items[0].metadata_json["bid_id"] == "bid-1"


def test_document_url_extractors_and_safe_filenames():
    from app.scrapers.bund import BundScraper
    from app.scrapers.ted import TEDScraper
    from app.services.tender_documents import safe_document_filename

    ted = TEDScraper()
    urls = ted._document_urls(
        {
            "links": {
                "html": {"ENG": "https://example.test/notice"},
                "pdf": {"ENG": "https://example.test/documents/spec.pdf"},
            }
        }
    )
    assert urls == ["https://example.test/documents/spec.pdf"]

    bund = BundScraper()
    attachments = bund._attachment_urls(
        "https://service.bund.de/detail",
        '<a href="/files/spec.pdf">PDF</a><a href="https://example.test/readme.html">HTML</a>',
    )
    assert attachments == ["https://service.bund.de/files/spec.pdf"]
    assert safe_document_filename("https://example.test/files/My Spec (Final).pdf?x=1") == "My-Spec-Final-.pdf"


def test_can_fetch_url_async_offloads_sync_policy(monkeypatch):
    from app.services import scraper_policy

    calls = []

    def fake_can_fetch_url(url, user_agent=scraper_policy.SCRAPER_USER_AGENT):
        calls.append((url, user_agent))
        return True

    monkeypatch.setattr(scraper_policy, "can_fetch_url", fake_can_fetch_url)

    assert asyncio.run(scraper_policy.can_fetch_url_async("https://example.test/spec.pdf")) is True
    assert calls == [("https://example.test/spec.pdf", scraper_policy.SCRAPER_USER_AGENT)]


def test_jwks_connection_error_returns_503(monkeypatch):
    from fastapi.security import HTTPAuthorizationCredentials
    from jwt import PyJWKClientConnectionError
    from app import security

    async def fake_bearer_scheme(_request):
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")

    def fake_decode(_token):
        raise PyJWKClientConnectionError("jwks unavailable")

    request = SimpleNamespace(state=SimpleNamespace(), cookies={})
    monkeypatch.setattr(security, "bearer_scheme", fake_bearer_scheme)
    monkeypatch.setattr(security, "_decode_clerk_token", fake_decode)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(security.require_user(request))

    assert exc.value.status_code == 503


def test_seed_business_skips_existing_profile_without_force(monkeypatch):
    from app.scripts import seed_business as seed_module

    existing = SimpleNamespace(
        id=uuid4(),
        name="Existing GmbH",
        certifications=[{"name": "ISO 27001"}],
    )

    class SeedQuery:
        def filter(self, *args):
            return self

        def first(self):
            return existing

    class SeedSession:
        def query(self, model):
            return SeedQuery()

        def close(self):
            return None

    monkeypatch.setenv("CUSTOMER_NAME", "Existing GmbH")
    monkeypatch.setenv("CUSTOMER_BRANCHE", "IT")
    monkeypatch.setenv("CUSTOMER_REGION", "Germany")
    monkeypatch.delenv("CUSTOMER_SEED_FORCE", raising=False)
    monkeypatch.setattr(seed_module, "SessionLocal", lambda: SeedSession())

    result = seed_module.seed_business()

    assert result["skipped"] is True
    assert existing.certifications == [{"name": "ISO 27001"}]
