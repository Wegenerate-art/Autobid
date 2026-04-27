from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
import json
from uuid import UUID
from app.services.claude import call_claude_text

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


@router.post("/ai/analyse/{tender_id}")
async def analyse_tender(tender_id: UUID, db: Session = Depends(get_db)):
    # Load tender
    tender = db.query(models.Tender).filter(
        models.Tender.id == tender_id
    ).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    # Load first customer (Wegenerate GmbH)
    customer = db.query(models.Customer).first()
    if not customer:
        raise HTTPException(status_code=404, detail="No customer profile found")

    # Build prompt
    prompt = f"""You are a tender analysis assistant for {customer.name}, 
a company in the {customer.branche} sector operating in {customer.region}.

Company profile:
- CPV codes they work with: {', '.join(customer.cpv_codes or [])}
- Hourly rate: EUR {customer.stundensatz_eur}
- Target margin: {customer.marge_prozent}%
- Min contract volume: EUR {customer.min_volume_eur}
- Max contract volume: EUR {customer.max_volume_eur}
- Tone: {customer.tonalitaet}

Tender to analyse:
- Title: {tender.title}
- Buyer: {tender.vergabestelle or 'Unknown'}
- CPV code: {tender.cpv_code or 'Unknown'}
- URL: {tender.url or 'N/A'}

Please provide:
1. A match score from 0-100 indicating how relevant this tender is for the company
2. A 2-3 sentence summary of what this tender is about
3. A recommendation: PURSUE, CONSIDER, or SKIP
4. One sentence explaining your recommendation

Respond in this exact JSON format:
{{
  "match_score": <number 0-100>,
  "summary": "<2-3 sentence summary>",
  "recommendation": "<PURSUE|CONSIDER|SKIP>",
  "reasoning": "<one sentence>"
}}"""

    # Parse Claude's response
    try:
        text = await call_claude_text(prompt, max_tokens=500)
        analysis = validate_analysis_payload(json.loads(text))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Claude API returned invalid analysis JSON") from exc

    # Save match score to tender
    tender.match_score = analysis["match_score"]
    tender.parsed_data = {
        **(tender.parsed_data or {}),
        "analysis": analysis,
    }
    db.commit()

    return {
        "tender_id": str(tender_id),
        "tender_title": tender.title,
        "customer": customer.name,
        "match_score": analysis["match_score"],
        "summary": analysis["summary"],
        "recommendation": analysis["recommendation"],
        "reasoning": analysis["reasoning"]
    }
