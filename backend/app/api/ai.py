from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session
from app import models
import json
from uuid import UUID
from app.services.claude import call_claude_text
from app.services.business_profile import format_business_profile_for_prompt
from app.services.prompts import render_prompt
from app.services.qualification import assess_tender_qualification, stricter_recommendation
from app.services.tender_parser import build_parsed_data_for_tender

router = APIRouter()

def validate_analysis_payload(payload):
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="Claude API returned invalid analysis JSON")

    required_fields = ("match_score", "summary", "recommendation", "reasoning")
    if any(field not in payload for field in required_fields):
        raise HTTPException(status_code=502, detail="Claude API returned incomplete analysis JSON")

    try:
        match_score = int(payload["match_score"])
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Claude API returned invalid match score") from exc

    if match_score < 0 or match_score > 100:
        raise HTTPException(status_code=502, detail="Claude API returned match score outside 0-100")

    return {
        "match_score": match_score,
        "summary": str(payload["summary"]),
        "recommendation": str(payload["recommendation"]),
        "reasoning": str(payload["reasoning"]),
    }


def _match_status(recommendation: str) -> str:
    if recommendation == "PURSUE":
        return "ready_for_draft"
    if recommendation == "CONSIDER":
        return "review_only"
    return "skipped"


def _upsert_analysis_match(
    db: Session,
    tender: models.Tender,
    business: models.Business,
    analysis: dict,
    qualification: dict,
) -> models.TenderMatch:
    match = (
        db.query(models.TenderMatch)
        .filter(models.TenderMatch.tender_id == tender.id, models.TenderMatch.business_id == business.id)
        .first()
    )
    if not match:
        match = models.TenderMatch(tender_id=tender.id, business_id=business.id, customer_id=None)
        db.add(match)

    match.business_id = business.id
    match.customer_id = None
    match.fit_score = analysis["match_score"]
    match.confidence = qualification["confidence"]
    match.recommendation = analysis["recommendation"]
    match.reasoning = analysis["reasoning"]
    match.qualification = {
        **qualification,
        "analysis": {
            "match_score": analysis["match_score"],
            "summary": analysis["summary"],
            "recommendation": analysis["recommendation"],
            "reasoning": analysis["reasoning"],
        },
    }
    match.status = _match_status(analysis["recommendation"])
    match.updated_at = datetime.now(timezone.utc)
    return match


@router.post("/ai/analyse/{tender_id}")
async def analyse_tender(tender_id: UUID):
    raise HTTPException(
        status_code=410,
        detail="Use POST /businesses/{business_id}/analyse/{tender_id} for business-scoped analysis.",
    )


async def analyse_tender_for_business(tender: models.Tender, business: models.Business, db: Session):
    qualification = assess_tender_qualification(business, tender)
    parsed_tender = build_parsed_data_for_tender(tender)

    prompt = render_prompt(
        "analyse_tender.md",
        business_name=business.name,
        business_sector=business.branche,
        business_region=business.region,
        business_profile=format_business_profile_for_prompt(business),
        tender_title=tender.title,
        tender_buyer=tender.vergabestelle or "Unknown",
        tender_cpv_code=tender.cpv_code or "Unknown",
        tender_url=tender.url or "N/A",
        structured_tender_json=json.dumps(parsed_tender, indent=2, default=str),
        qualification_json=json.dumps(qualification, indent=2),
    )

    # Parse Claude's response
    try:
        text = await call_claude_text(prompt, max_tokens=500, task="match")
        analysis = validate_analysis_payload(json.loads(text))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Claude API returned invalid analysis JSON") from exc

    analysis["match_score"] = min(analysis["match_score"], qualification["fit_score"])
    analysis["recommendation"] = stricter_recommendation(qualification["recommendation"], analysis["recommendation"])
    analysis["qualification"] = qualification

    match = _upsert_analysis_match(db, tender, business, analysis, qualification)
    if tender.match_score is None or analysis["match_score"] > tender.match_score:
        tender.match_score = analysis["match_score"]
    db.commit()
    db.refresh(match)

    return {
        "match_id": str(match.id),
        "tender_id": str(tender.id),
        "tender_title": tender.title,
        "business_id": str(business.id),
        "business": business.name,
        "match_score": analysis["match_score"],
        "summary": analysis["summary"],
        "recommendation": analysis["recommendation"],
        "reasoning": analysis["reasoning"],
        "qualification": match.qualification,
    }
