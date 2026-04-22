from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
import httpx
import os

router = APIRouter()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

@router.post("/ai/analyse/{tender_id}")
async def analyse_tender(tender_id: str, db: Session = Depends(get_db)):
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

    # Call Claude API
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json={
                "model": "claude-sonnet-4-20250514",
                "max_tokens": 500,
                "messages": [{"role": "user", "content": prompt}]
            }
        )
        response.raise_for_status()
        result = response.json()

    # Parse Claude's response
    import json
    text = result["content"][0]["text"]
    analysis = json.loads(text)

    # Save match score to tender
    tender.match_score = analysis["match_score"]
    db.commit()

    return {
        "tender_id": tender_id,
        "tender_title": tender.title,
        "customer": customer.name,
        "match_score": analysis["match_score"],
        "summary": analysis["summary"],
        "recommendation": analysis["recommendation"],
        "reasoning": analysis["reasoning"]
    }