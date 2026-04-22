from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
import httpx
import os

router = APIRouter()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

@router.post("/ai/generate-bid/{tender_id}")
async def generate_bid(tender_id: str, db: Session = Depends(get_db)):
    tender = db.query(models.Tender).filter(
        models.Tender.id == tender_id
    ).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    customer = db.query(models.Customer).first()
    if not customer:
        raise HTTPException(status_code=404, detail="No customer profile found")

    prompt = f"""You are a professional bid writer for {customer.name}, 
a company specialising in {customer.branche} based in {customer.region}.

Write a professional bid response for the following public tender:

Tender Title: {tender.title}
Procuring Entity: {tender.vergabestelle or 'Unknown'}
Tender Reference: {tender.external_id}
Tender URL: {tender.url or 'N/A'}

Company Profile:
- Name: {customer.name}
- Specialisation: {customer.branche}
- Region: {customer.region}
- CPV expertise: {', '.join(customer.cpv_codes or [])}
- Hourly rate: EUR {customer.stundensatz_eur}
- Tone: {customer.tonalitaet}

Write a complete bid response with these sections:
1. Executive Summary (2-3 sentences introducing the company and intent)
2. Understanding of Requirements (2-3 sentences showing comprehension of what is needed)
3. Proposed Approach (3-4 sentences describing how the company would deliver)
4. Why {customer.name} (2-3 sentences on unique qualifications)
5. Proposed Timeline (3-4 bullet points with realistic milestones)
6. Closing Statement (1-2 sentences)

Tone: {customer.tonalitaet}
Language: English
Format: Professional bid document, no markdown, plain text with section headers."""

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
                "max_tokens": 1500,
                "messages": [{"role": "user", "content": prompt}]
            }
        )
        response.raise_for_status()
        result = response.json()

    bid_text = result["content"][0]["text"]

    # Save bid to database
    db_bid = models.Bid(
        tender_id=tender.id,
        status="draft",
        kalkulation={
            "stundensatz_eur": float(customer.stundensatz_eur or 0),
            "marge_prozent": float(customer.marge_prozent or 0),
        }
    )
    db.add(db_bid)
    db.commit()
    db.refresh(db_bid)

    # Update tender status
    tender.status = "bid_generated"
    db.commit()

    return {
        "bid_id": str(db_bid.id),
        "tender_id": tender_id,
        "tender_title": tender.title,
        "customer": customer.name,
        "status": "draft",
        "bid_text": bid_text
    }