from uuid import UUID
import json

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.business_profile import format_business_profile_for_prompt
from app.services.claude import call_claude_text
from app.services.documents import write_bid_docx, write_bid_pdf
from app.services.prompts import render_prompt
from app.services.qualification import assess_tender_qualification
from app.services.tender_parser import build_parsed_data_for_tender


def resolve_business(db: Session, business_id: UUID) -> models.Business:
    business = db.query(models.Business).filter(models.Business.id == business_id).first()
    if business:
        return business

    raise HTTPException(status_code=404, detail="Business profile not found")


def build_bid_prompt(tender: models.Tender, business: models.Business) -> str:
    parsed_tender = build_parsed_data_for_tender(tender)
    return render_prompt(
        "generate_bid.md",
        business_name=business.name,
        business_sector=business.branche,
        business_region=business.region,
        business_profile=format_business_profile_for_prompt(business),
        tender_title=tender.title,
        tender_buyer=tender.vergabestelle or "Unknown",
        tender_reference=tender.external_id,
        tender_url=tender.url or "N/A",
        structured_tender_json=json.dumps(parsed_tender, indent=2, default=str),
        tone=business.tonalitaet or "Professional",
    )


async def generate_bid_draft(
    db: Session,
    tender: models.Tender,
    business: models.Business,
    *,
    status: str = "draft",
    override_reason: str | None = None,
) -> models.Bid:
    qualification = assess_tender_qualification(business, tender)
    override_reason = str(override_reason or "").strip()
    override_used = bool(override_reason)
    if qualification["recommendation"] == "SKIP" and not override_used:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Bid generation blocked by qualification rules",
                "recommendation": qualification["recommendation"],
                "qualification": qualification,
            },
        )

    bid_text = await call_claude_text(build_bid_prompt(tender, business), max_tokens=1500, task="bid_generation")

    db_bid = models.Bid(
        tender_id=tender.id,
        business_id=business.id,
        customer_id=None,
        status=status,
        generated_text=bid_text,
        kalkulation={
            "stundensatz_eur": float(business.stundensatz_eur or 0),
            "marge_prozent": float(business.marge_prozent or 0),
            "qualification_snapshot": qualification,
            "recommendation": qualification["recommendation"],
            "missing_requirements": qualification["missing_requirements"],
            "qualification_gaps": qualification["qualification_gaps"],
            "override_used": override_used,
            "override_reason": override_reason or None,
        },
    )
    db.add(db_bid)
    db.commit()
    db.refresh(db_bid)

    docx_path, docx_filename = write_bid_docx(db_bid.id, tender.title, business.name, bid_text)
    pdf_path, _pdf_filename = write_bid_pdf(db_bid.id, tender.title, business.name, bid_text)
    db_bid.docx_path = docx_path
    db_bid.docx_filename = docx_filename
    db_bid.pdf_path = pdf_path
    tender.status = "bid_generated"
    db.commit()
    db.refresh(db_bid)
    return db_bid
