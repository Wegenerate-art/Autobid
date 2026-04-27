from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from uuid import UUID
from app.services.claude import call_claude_text
from app.services.documents import write_bid_docx, write_bid_pdf

router = APIRouter()


def _number_or_none(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _bid_financials(bid: models.Bid, customer: models.Customer | None):
    kalkulation = bid.kalkulation or {}
    hourly_rate = kalkulation.get("stundensatz_eur")
    margin = kalkulation.get("marge_prozent")
    return {
        "hourly_rate_eur": _number_or_none(hourly_rate if hourly_rate is not None else getattr(customer, "stundensatz_eur", None)),
        "margin_percent": _number_or_none(margin if margin is not None else getattr(customer, "marge_prozent", None)),
    }


def _serialize_bid(bid: models.Bid, tender: models.Tender | None, customer: models.Customer | None, include_text: bool = False):
    payload = {
        "id": str(bid.id),
        "tender_id": str(bid.tender_id),
        "tender_title": tender.title if tender else None,
        "tender_external_id": tender.external_id if tender else None,
        "status": bid.status,
        "match_score": tender.match_score if tender else None,
        "docx_filename": bid.docx_filename,
        "download_url": f"/bids/{bid.id}/download" if bid.docx_path else None,
        "pdf_download_url": f"/bids/{bid.id}/download.pdf" if bid.generated_text else None,
        "created_at": bid.created_at.isoformat() if bid.created_at else None,
        **_bid_financials(bid, customer),
    }
    if include_text:
        payload["bid_text"] = bid.generated_text
    return payload


@router.post("/ai/generate-bid/{tender_id}")
async def generate_bid(tender_id: UUID, db: Session = Depends(get_db)):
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

    bid_text = await call_claude_text(prompt, max_tokens=1500)

    # Save bid to database
    db_bid = models.Bid(
        tender_id=tender.id,
        status="draft",
        generated_text=bid_text,
        kalkulation={
            "stundensatz_eur": float(customer.stundensatz_eur or 0),
            "marge_prozent": float(customer.marge_prozent or 0),
        }
    )
    db.add(db_bid)
    db.commit()
    db.refresh(db_bid)

    docx_path, docx_filename = write_bid_docx(db_bid.id, tender.title, customer.name, bid_text)
    pdf_path, _pdf_filename = write_bid_pdf(db_bid.id, tender.title, customer.name, bid_text)
    db_bid.docx_path = docx_path
    db_bid.docx_filename = docx_filename
    db_bid.pdf_path = pdf_path

    # Update tender status
    tender.status = "bid_generated"
    db.commit()
    db.refresh(db_bid)

    return {
        "bid_id": str(db_bid.id),
        "tender_id": str(tender_id),
        "tender_title": tender.title,
        "tender_external_id": tender.external_id,
        "customer": customer.name,
        "status": "draft",
        "match_score": tender.match_score,
        "hourly_rate_eur": float(customer.stundensatz_eur or 0),
        "margin_percent": float(customer.marge_prozent or 0),
        "bid_text": bid_text,
        "docx_filename": docx_filename,
        "download_url": f"/bids/{db_bid.id}/download",
        "pdf_download_url": f"/bids/{db_bid.id}/download.pdf",
    }


@router.get("/bids")
def list_bids(db: Session = Depends(get_db)):
    bids = db.query(models.Bid).order_by(models.Bid.created_at.desc()).all()
    tender_ids = [bid.tender_id for bid in bids]
    tenders = {
        tender.id: tender
        for tender in db.query(models.Tender).filter(models.Tender.id.in_(tender_ids)).all()
    } if tender_ids else {}
    customer = db.query(models.Customer).first()
    return {
        "bids": [_serialize_bid(bid, tenders.get(bid.tender_id), customer) for bid in bids]
    }


@router.get("/bids/{bid_id}")
def get_bid(bid_id: UUID, db: Session = Depends(get_db)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    customer = db.query(models.Customer).first()
    return _serialize_bid(bid, tender, customer, include_text=True)


@router.get("/bids/{bid_id}/download")
def download_bid(bid_id: UUID, db: Session = Depends(get_db)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid or not bid.docx_path:
        raise HTTPException(status_code=404, detail="Bid document not found")
    path = Path(bid.docx_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Bid document file is missing")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=bid.docx_filename or path.name,
    )


@router.get("/bids/{bid_id}/download.pdf")
def download_bid_pdf(bid_id: UUID, db: Session = Depends(get_db)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid or not bid.generated_text:
        raise HTTPException(status_code=404, detail="Bid PDF source not found")

    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    customer = db.query(models.Customer).first()
    tender_title = tender.title if tender else "Bid"
    customer_name = customer.name if customer else "AutoBid"

    path = Path(bid.pdf_path) if bid.pdf_path else None
    if not path or not path.exists():
        pdf_path, _filename = write_bid_pdf(bid.id, tender_title, customer_name, bid.generated_text)
        bid.pdf_path = pdf_path
        db.commit()
        path = Path(pdf_path)

    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
    )
