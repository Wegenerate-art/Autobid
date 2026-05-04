from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import models
from app.api.ai import analyse_tender_for_business
from app.api.bid import BidGenerateRequest, generate_bid_for_business as generate_bid_response_for_business
from app.database import get_db
from app.security import AuthContext, require_user
from app.services.audit import add_domain_event
from app.services.tenancy import (
    authorize_business_access,
    can_create_business,
    create_owner_membership,
    require_role,
    scope_business_query,
)

router = APIRouter()


class CertificationProfile(BaseModel):
    name: str = Field(min_length=1)
    issuer: Optional[str] = None
    valid_until: Optional[str] = None
    notes: Optional[str] = None


class PastProjectProfile(BaseModel):
    title: str = Field(min_length=1)
    client: Optional[str] = None
    sector: Optional[str] = None
    region: Optional[str] = None
    cpv_codes: List[str] = Field(default_factory=list)
    value_eur: Optional[float] = Field(default=None, ge=0)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)
    summary: Optional[str] = None


class CpvExpertiseProfile(BaseModel):
    code: str = Field(min_length=1)
    label: Optional[str] = None
    confidence: Optional[str] = None
    experience_level: Optional[str] = None
    project_count: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None
    verification_status: Optional[str] = None


class TeamCapacityProfile(BaseModel):
    team_size: Optional[int] = Field(default=None, ge=0)
    available_fte: Optional[float] = Field(default=None, ge=0)
    max_parallel_bids: Optional[int] = Field(default=None, ge=0)
    delivery_capacity_notes: Optional[str] = None


class RequiredLicenseProfile(BaseModel):
    name: str = Field(min_length=1)
    jurisdiction: Optional[str] = None
    valid_until: Optional[str] = None
    notes: Optional[str] = None


class NoBidRuleProfile(BaseModel):
    rule_type: str = Field(min_length=1)
    value: Optional[str] = None
    reason: Optional[str] = None


class BusinessCreate(BaseModel):
    name: str
    branche: str
    region: str
    cpv_codes: Optional[List[str]] = Field(default_factory=list)
    stundensatz_eur: Optional[float] = None
    marge_prozent: Optional[float] = None
    min_volume_eur: Optional[float] = None
    max_volume_eur: Optional[float] = None
    tonalitaet: Optional[str] = None
    certifications: List[CertificationProfile] = Field(default_factory=list)
    past_projects: List[PastProjectProfile] = Field(default_factory=list)
    served_regions: List[str] = Field(default_factory=list)
    cpv_expertise: List[CpvExpertiseProfile] = Field(default_factory=list)
    team_capacity: TeamCapacityProfile = Field(default_factory=TeamCapacityProfile)
    languages: List[str] = Field(default_factory=list)
    required_licenses: List[RequiredLicenseProfile] = Field(default_factory=list)
    no_bid_rules: List[NoBidRuleProfile] = Field(default_factory=list)


class BusinessUpdate(BusinessCreate):
    name: Optional[str] = None
    branche: Optional[str] = None
    region: Optional[str] = None


def _serialize_business(business: models.Business) -> dict:
    return {
        "id": str(business.id),
        "legacy_customer_id": str(business.legacy_customer_id) if business.legacy_customer_id else None,
        "name": business.name,
        "branche": business.branche,
        "region": business.region,
        "cpv_codes": business.cpv_codes or [],
        "stundensatz_eur": business.stundensatz_eur,
        "marge_prozent": business.marge_prozent,
        "min_volume_eur": business.min_volume_eur,
        "max_volume_eur": business.max_volume_eur,
        "tonalitaet": business.tonalitaet,
        "certifications": business.certifications or [],
        "past_projects": business.past_projects or [],
        "served_regions": business.served_regions or [],
        "cpv_expertise": business.cpv_expertise or [],
        "team_capacity": business.team_capacity or {},
        "languages": business.languages or [],
        "required_licenses": business.required_licenses or [],
        "no_bid_rules": business.no_bid_rules or [],
        "created_at": business.created_at.isoformat() if business.created_at else None,
    }


def _auth_or_none(auth: AuthContext | object | None) -> AuthContext | None:
    return auth if isinstance(auth, AuthContext) else None


def _get_business_or_404(db: Session, business_id: UUID, auth: AuthContext | object | None = None) -> models.Business:
    business = db.query(models.Business).filter(models.Business.id == business_id).first()
    if not business:
        raise HTTPException(status_code=404, detail="Business not found")
    authorize_business_access(db, _auth_or_none(auth), business.id)
    return business


def _get_tender_or_404(db: Session, tender_id: UUID) -> models.Tender:
    tender = db.query(models.Tender).filter(models.Tender.id == tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")
    return tender


@router.get("/businesses")
def get_businesses(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    businesses = scope_business_query(db.query(models.Business), db, _auth_or_none(auth)).all()
    return {"businesses": [_serialize_business(business) for business in businesses]}


@router.post("/businesses")
def create_business(payload: BusinessCreate, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    active_auth = _auth_or_none(auth)
    if active_auth and not can_create_business(db, active_auth):
        raise HTTPException(status_code=403, detail="Only owners or admins can create businesses")

    business = models.Business(
        name=payload.name,
        branche=payload.branche,
        region=payload.region,
        cpv_codes=payload.cpv_codes,
        stundensatz_eur=payload.stundensatz_eur,
        marge_prozent=payload.marge_prozent,
        min_volume_eur=payload.min_volume_eur,
        max_volume_eur=payload.max_volume_eur,
        tonalitaet=payload.tonalitaet,
        certifications=[item.model_dump(exclude_none=True) for item in payload.certifications],
        past_projects=[item.model_dump(exclude_none=True) for item in payload.past_projects],
        served_regions=payload.served_regions,
        cpv_expertise=[item.model_dump(exclude_none=True) for item in payload.cpv_expertise],
        team_capacity=payload.team_capacity.model_dump(exclude_none=True),
        languages=payload.languages,
        required_licenses=[item.model_dump(exclude_none=True) for item in payload.required_licenses],
        no_bid_rules=[item.model_dump(exclude_none=True) for item in payload.no_bid_rules],
    )
    db.add(business)
    if hasattr(db, "flush"):
        db.flush()
        create_owner_membership(db, active_auth, business.id)
    db.commit()
    db.refresh(business)
    return _serialize_business(business)


@router.get("/businesses/{business_id}")
def get_business(business_id: UUID, db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    return _serialize_business(_get_business_or_404(db, business_id, auth))


@router.put("/businesses/{business_id}")
def update_business(
    business_id: UUID,
    payload: BusinessUpdate,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    business = _get_business_or_404(db, business_id, auth)
    require_role(db, _auth_or_none(auth), business.id, min_role="admin")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if isinstance(value, list):
            value = [item.model_dump(exclude_none=True) if isinstance(item, BaseModel) else item for item in value]
        elif isinstance(value, BaseModel):
            value = value.model_dump(exclude_none=True)
        setattr(business, field, value)
    db.commit()
    db.refresh(business)
    return _serialize_business(business)


@router.post("/businesses/{business_id}/analyse/{tender_id}")
async def analyse_for_business(
    business_id: UUID,
    tender_id: UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    business = _get_business_or_404(db, business_id, auth)
    tender = _get_tender_or_404(db, tender_id)
    return await analyse_tender_for_business(tender, business, db)


@router.post("/businesses/{business_id}/generate-bid/{tender_id}")
async def generate_bid_for_business_route(
    business_id: UUID,
    tender_id: UUID,
    payload: BidGenerateRequest | None = None,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    business = _get_business_or_404(db, business_id, auth)
    tender = _get_tender_or_404(db, tender_id)
    result = await generate_bid_response_for_business(
        tender,
        business,
        db,
        override_reason=payload.override_reason if payload else None,
    )
    add_domain_event(
        db,
        action="bid_generated",
        auth=auth,
        metadata={
            "bid_id": result.get("bid_id"),
            "tender_id": result.get("tender_id"),
            "business_id": result.get("business_id"),
            "recommendation": result.get("recommendation"),
            "override_used": result.get("override_used"),
            "override_reason": result.get("override_reason"),
        },
    )
    return result
