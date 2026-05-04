from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from uuid import UUID
from app.security import AuthContext, require_user
from app.services.bids import generate_bid_draft
from app.services.documents import write_bid_pdf
from app.services.tenancy import authorize_business_access, visible_business_ids

router = APIRouter()


class BidGenerateRequest(BaseModel):
    override_reason: str | None = None


def _auth_or_none(auth: AuthContext | object | None) -> AuthContext | None:
    return auth if isinstance(auth, AuthContext) else None


def _number_or_none(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _bid_financials(bid: models.Bid, business: models.Business | None):
    kalkulation = bid.kalkulation or {}
    hourly_rate = kalkulation.get("stundensatz_eur")
    margin = kalkulation.get("marge_prozent")
    return {
        "hourly_rate_eur": _number_or_none(hourly_rate if hourly_rate is not None else getattr(business, "stundensatz_eur", None)),
        "margin_percent": _number_or_none(margin if margin is not None else getattr(business, "marge_prozent", None)),
    }


def _serialize_bid(bid: models.Bid, tender: models.Tender | None, business: models.Business | None, include_text: bool = False):
    kalkulation = bid.kalkulation or {}
    payload = {
        "id": str(bid.id),
        "tender_id": str(bid.tender_id),
        "business_id": str(bid.business_id) if bid.business_id else None,
        "business": business.name if business else None,
        "tender_title": tender.title if tender else None,
        "tender_external_id": tender.external_id if tender else None,
        "status": bid.status,
        "match_score": tender.match_score if tender else None,
        "docx_filename": bid.docx_filename,
        "download_url": f"/bids/{bid.id}/download" if bid.docx_path else None,
        "pdf_download_url": f"/bids/{bid.id}/download.pdf" if bid.generated_text else None,
        "created_at": bid.created_at.isoformat() if bid.created_at else None,
        "recommendation": kalkulation.get("recommendation"),
        "qualification": kalkulation.get("qualification_snapshot"),
        "override_used": bool(kalkulation.get("override_used")),
        "override_reason": kalkulation.get("override_reason"),
        **_bid_financials(bid, business),
    }
    if include_text:
        payload["bid_text"] = bid.generated_text
    return payload


@router.post("/ai/generate-bid/{tender_id}")
async def generate_bid(tender_id: UUID):
    raise HTTPException(
        status_code=410,
        detail="Use POST /businesses/{business_id}/generate-bid/{tender_id} for business-scoped bid generation.",
    )


async def generate_bid_for_business(
    tender: models.Tender,
    business: models.Business,
    db: Session,
    override_reason: str | None = None,
):
    db_bid = await generate_bid_draft(db, tender, business, override_reason=override_reason)
    kalkulation = db_bid.kalkulation or {}

    return {
        "bid_id": str(db_bid.id),
        "tender_id": str(tender.id),
        "tender_title": tender.title,
        "tender_external_id": tender.external_id,
        "business_id": str(business.id),
        "business": business.name,
        "status": "draft",
        "match_score": tender.match_score,
        "hourly_rate_eur": float(business.stundensatz_eur or 0),
        "margin_percent": float(business.marge_prozent or 0),
        "bid_text": db_bid.generated_text,
        "docx_filename": db_bid.docx_filename,
        "download_url": f"/bids/{db_bid.id}/download",
        "pdf_download_url": f"/bids/{db_bid.id}/download.pdf",
        "recommendation": kalkulation.get("recommendation"),
        "qualification": kalkulation.get("qualification_snapshot"),
        "override_used": bool(kalkulation.get("override_used")),
        "override_reason": kalkulation.get("override_reason"),
    }


@router.get("/bids")
def list_bids(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    query = db.query(models.Bid)
    business_ids = visible_business_ids(db, _auth_or_none(auth))
    if business_ids is not None:
        if not business_ids:
            return {"bids": []}
        query = query.filter(models.Bid.business_id.in_(business_ids))
    bids = query.order_by(models.Bid.created_at.desc()).all()
    tender_ids = [bid.tender_id for bid in bids]
    tenders = {
        tender.id: tender
        for tender in db.query(models.Tender).filter(models.Tender.id.in_(tender_ids)).all()
    } if tender_ids else {}
    business_ids = [bid.business_id for bid in bids if bid.business_id]
    businesses = {
        business.id: business
        for business in db.query(models.Business).filter(models.Business.id.in_(business_ids)).all()
    } if business_ids else {}
    return {
        "bids": [_serialize_bid(bid, tenders.get(bid.tender_id), businesses.get(bid.business_id)) for bid in bids]
    }


@router.get("/bids/{bid_id}")
def get_bid(bid_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    authorize_business_access(db, _auth_or_none(auth), bid.business_id)
    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    business = db.query(models.Business).filter(models.Business.id == bid.business_id).first() if bid.business_id else None
    return _serialize_bid(bid, tender, business, include_text=True)


@router.get("/bids/{bid_id}/download")
def download_bid(bid_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid or not bid.docx_path:
        raise HTTPException(status_code=404, detail="Bid document not found")
    authorize_business_access(db, _auth_or_none(auth), bid.business_id)
    path = Path(bid.docx_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Bid document file is missing")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=bid.docx_filename or path.name,
    )


@router.get("/bids/{bid_id}/download.pdf")
def download_bid_pdf(bid_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid or not bid.generated_text:
        raise HTTPException(status_code=404, detail="Bid PDF source not found")
    authorize_business_access(db, _auth_or_none(auth), bid.business_id)

    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    business = db.query(models.Business).filter(models.Business.id == bid.business_id).first() if bid.business_id else None
    tender_title = tender.title if tender else "Bid"
    business_name = business.name if business else "AutoBid"

    path = Path(bid.pdf_path) if bid.pdf_path else None
    if not path or not path.exists():
        pdf_path, _filename = write_bid_pdf(bid.id, tender_title, business_name, bid.generated_text)
        bid.pdf_path = pdf_path
        db.commit()
        path = Path(pdf_path)

    return FileResponse(
        path,
        media_type="application/pdf",
        filename=path.name,
    )
