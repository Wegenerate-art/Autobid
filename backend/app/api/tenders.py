from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from pydantic import BaseModel
from typing import Optional
import uuid

router = APIRouter()

class TenderCreate(BaseModel):
    external_id: str
    portal_id: str
    title: str
    vergabestelle: Optional[str] = None
    cpv_code: Optional[str] = None
    url: Optional[str] = None

@router.get("/tenders")
def get_tenders(db: Session = Depends(get_db)):
    tenders = db.query(models.Tender).all()
    return {"tenders": [{"id": str(t.id), "title": t.title, "status": t.status} for t in tenders]}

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
def get_tender(tender_id: str, db: Session = Depends(get_db)):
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
        "status": tender.status,
        "url": tender.url,
        "created_at": str(tender.created_at)
    }