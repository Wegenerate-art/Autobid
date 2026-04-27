from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from pydantic import BaseModel
from typing import Optional
from uuid import UUID

router = APIRouter()

class TenderCreate(BaseModel):
    external_id: str
    portal_id: str
    title: str
    vergabestelle: Optional[str] = None
    cpv_code: Optional[str] = None
    url: Optional[str] = None


class TenderStatusUpdate(BaseModel):
    status: str

@router.get("/tenders")
def get_tenders(db: Session = Depends(get_db)):
    tenders = db.query(models.Tender).all()
    return {
        "tenders": [
            {
                "id": str(t.id),
                "title": t.title,
                "vergabestelle": t.vergabestelle,
                "status": t.status,
                "match_score": t.match_score,
                "deadline": t.deadline.isoformat() if t.deadline else None,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tenders
        ]
    }

@router.post("/tenders")
def create_tender(tender: TenderCreate, db: Session = Depends(get_db)):
    db_tender = models.Tender(
        external_id=tender.external_id,
        portal_id=tender.portal_id,
        title=tender.title,
        vergabestelle=tender.vergabestelle,
        cpv_code=tender.cpv_code,
        url=tender.url
    )
    db.add(db_tender)
    db.commit()
    db.refresh(db_tender)
    return {"id": str(db_tender.id), "title": db_tender.title, "status": db_tender.status}

@router.get("/tenders/{tender_id}")
def get_tender(tender_id: UUID, db: Session = Depends(get_db)):
    tender = db.query(models.Tender).filter(
        models.Tender.id == tender_id
    ).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return {
        "id": str(tender.id),
        "external_id": tender.external_id,
        "title": tender.title,
        "vergabestelle": tender.vergabestelle,
        "cpv_code": tender.cpv_code,
        "match_score": tender.match_score,
        "status": tender.status,
        "url": tender.url,
        "deadline": tender.deadline.isoformat() if tender.deadline else None,
        "created_at": tender.created_at.isoformat() if tender.created_at else None
    }


@router.patch("/tenders/{tender_id}/status")
def update_tender_status(tender_id: UUID, payload: TenderStatusUpdate, db: Session = Depends(get_db)):
    allowed = {"new", "reviewed", "bid_generated", "submitted", "won", "lost"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid tender status")
    tender = db.query(models.Tender).filter(models.Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    tender.status = payload.status
    db.commit()
    return {"id": str(tender.id), "status": tender.status}
