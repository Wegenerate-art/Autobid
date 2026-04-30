from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from pydantic import BaseModel
from typing import Any, Optional
from uuid import UUID
from datetime import datetime

from app.services.tender_parser import build_parsed_data, build_parsed_data_for_tender
from app.security import AuthContext, require_user
from app.services.tenancy import visible_business_ids

router = APIRouter()

class TenderCreate(BaseModel):
    external_id: str
    portal_id: str
    title: str
    vergabestelle: Optional[str] = None
    cpv_code: Optional[str] = None
    volumen_eur: Optional[float] = None
    deadline: Optional[datetime] = None
    url: Optional[str] = None
    raw_data: Optional[dict[str, Any]] = None
    parsed_data: Optional[dict[str, Any]] = None


class TenderStatusUpdate(BaseModel):
    status: str


def _number_or_none(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _serialize_tender(tender: models.Tender, include_detail: bool = False):
    parsed_data = tender.parsed_data or build_parsed_data_for_tender(tender)
    payload = {
        "id": str(tender.id),
        "title": tender.title,
        "vergabestelle": tender.vergabestelle,
        "status": tender.status,
        "match_score": tender.match_score,
        "deadline": tender.deadline.isoformat() if tender.deadline else parsed_data.get("deadline"),
        "created_at": tender.created_at.isoformat() if tender.created_at else None,
        "cpv_code": tender.cpv_code,
        "cpv_codes": parsed_data.get("cpv_codes") or ([tender.cpv_code] if tender.cpv_code else []),
        "contract_value_eur": parsed_data.get("contract_value_eur") if parsed_data.get("contract_value_eur") is not None else _number_or_none(tender.volumen_eur),
        "location": parsed_data.get("location"),
        "region": parsed_data.get("region"),
        "language": parsed_data.get("language"),
        "required_certifications": parsed_data.get("required_certifications") or [],
    }
    if include_detail:
        payload.update(
            {
                "external_id": tender.external_id,
                "portal_id": tender.portal_id,
                "url": tender.url,
                "parsed_data": parsed_data,
            }
        )
    return payload


def _serialize_document(document: models.TenderDocument):
    return {
        "id": str(document.id),
        "tender_id": str(document.tender_id),
        "source_url": document.source_url,
        "filename": document.filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "sha256": document.sha256,
        "status": document.status,
        "download_url": f"/tenders/{document.tender_id}/documents/{document.id}/download",
        "created_at": document.created_at.isoformat() if document.created_at else None,
    }


def _auth_or_none(auth: AuthContext | object | None) -> AuthContext | None:
    return auth if isinstance(auth, AuthContext) else None


def _visible_tender_ids(db: Session, auth: AuthContext | None) -> list[UUID] | None:
    business_ids = visible_business_ids(db, auth)
    if business_ids is None:
        return None
    if not business_ids:
        return []
    matches = (
        db.query(models.TenderMatch)
        .filter(models.TenderMatch.business_id.in_(business_ids))
        .all()
    )
    return list({match.tender_id for match in matches})


def _authorize_tender_access(db: Session, auth: AuthContext | object | None, tender_id: UUID) -> None:
    tender_ids = _visible_tender_ids(db, _auth_or_none(auth))
    if tender_ids is not None and tender_id not in tender_ids:
        raise HTTPException(status_code=404, detail="Tender not found")

@router.get("/tenders")
def get_tenders(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    query = db.query(models.Tender)
    tender_ids = _visible_tender_ids(db, _auth_or_none(auth))
    if tender_ids is not None:
        if not tender_ids:
            return {"tenders": []}
        query = query.filter(models.Tender.id.in_(tender_ids))
    tenders = query.all()
    return {
        "tenders": [_serialize_tender(t) for t in tenders]
    }

@router.post("/tenders")
def create_tender(tender: TenderCreate, db: Session = Depends(get_db)):
    parsed_data = build_parsed_data(
        external_id=tender.external_id,
        portal_id=tender.portal_id,
        title=tender.title,
        vergabestelle=tender.vergabestelle,
        cpv_code=tender.cpv_code,
        volumen_eur=tender.volumen_eur,
        deadline=tender.deadline,
        url=tender.url,
        raw_data=tender.raw_data,
        parsed_data=tender.parsed_data,
    )
    db_tender = models.Tender(
        external_id=tender.external_id,
        portal_id=tender.portal_id,
        title=tender.title,
        vergabestelle=tender.vergabestelle,
        cpv_code=tender.cpv_code,
        volumen_eur=tender.volumen_eur,
        deadline=tender.deadline,
        url=tender.url,
        raw_data=tender.raw_data,
        parsed_data=parsed_data,
    )
    db.add(db_tender)
    db.commit()
    db.refresh(db_tender)
    return _serialize_tender(db_tender, include_detail=True)

@router.get("/tenders/{tender_id}")
def get_tender(tender_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    _authorize_tender_access(db, auth, tender_id)
    tender = db.query(models.Tender).filter(
        models.Tender.id == tender_id
    ).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return _serialize_tender(tender, include_detail=True)


@router.get("/tenders/{tender_id}/documents")
def list_tender_documents(tender_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    _authorize_tender_access(db, auth, tender_id)
    tender = db.query(models.Tender).filter(models.Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    documents = (
        db.query(models.TenderDocument)
        .filter(models.TenderDocument.tender_id == tender_id)
        .order_by(models.TenderDocument.created_at.desc())
        .all()
    )
    return {"documents": [_serialize_document(document) for document in documents]}


@router.get("/tenders/{tender_id}/documents/{document_id}/download")
def download_tender_document(
    tender_id: UUID,
    document_id: UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    _authorize_tender_access(db, auth, tender_id)
    document = (
        db.query(models.TenderDocument)
        .filter(models.TenderDocument.id == document_id, models.TenderDocument.tender_id == tender_id)
        .first()
    )
    if not document:
        raise HTTPException(status_code=404, detail="Tender document not found")
    path = Path(document.storage_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Tender document file is missing")
    return FileResponse(
        path,
        media_type=document.content_type or "application/octet-stream",
        filename=document.filename,
    )


@router.patch("/tenders/{tender_id}/status")
def update_tender_status(
    tender_id: UUID,
    payload: TenderStatusUpdate,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    _authorize_tender_access(db, auth, tender_id)
    allowed = {"new", "reviewed", "bid_generated", "submitted", "won", "lost"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid tender status")
    tender = db.query(models.Tender).filter(models.Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    tender.status = payload.status
    db.commit()
    return {"id": str(tender.id), "status": tender.status}
