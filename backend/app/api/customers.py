from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID

router = APIRouter()

class CustomerCreate(BaseModel):
    name: str
    branche: str
    region: str
    cpv_codes: Optional[List[str]] = Field(default_factory=list)
    stundensatz_eur: Optional[float] = None
    marge_prozent: Optional[float] = None
    min_volume_eur: Optional[float] = None
    max_volume_eur: Optional[float] = None
    tonalitaet: Optional[str] = None


class CustomerUpdate(CustomerCreate):
    name: Optional[str] = None
    branche: Optional[str] = None
    region: Optional[str] = None

@router.get("/customers")
def get_customers(db: Session = Depends(get_db)):
    customers = db.query(models.Customer).all()
    return {"customers": [
        {
            "id": str(c.id),
            "name": c.name,
            "branche": c.branche,
            "region": c.region,
            "cpv_codes": c.cpv_codes or [],
            "stundensatz_eur": c.stundensatz_eur,
            "marge_prozent": c.marge_prozent,
            "min_volume_eur": c.min_volume_eur,
            "max_volume_eur": c.max_volume_eur,
            "tonalitaet": c.tonalitaet,
        } for c in customers
    ]}

@router.post("/customers")
def create_customer(customer: CustomerCreate, db: Session = Depends(get_db)):
    db_customer = models.Customer(
        name=customer.name,
        branche=customer.branche,
        region=customer.region,
        cpv_codes=customer.cpv_codes,
        stundensatz_eur=customer.stundensatz_eur,
        marge_prozent=customer.marge_prozent,
        min_volume_eur=customer.min_volume_eur,
        max_volume_eur=customer.max_volume_eur,
        tonalitaet=customer.tonalitaet
    )
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return {
        "id": str(db_customer.id),
        "name": db_customer.name,
        "branche": db_customer.branche,
        "region": db_customer.region
    }

@router.get("/customers/{customer_id}")
def get_customer(customer_id: UUID, db: Session = Depends(get_db)):
    customer = db.query(models.Customer).filter(
        models.Customer.id == customer_id
    ).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {
        "id": str(customer.id),
        "name": customer.name,
        "branche": customer.branche,
        "region": customer.region,
        "cpv_codes": customer.cpv_codes or [],
        "stundensatz_eur": customer.stundensatz_eur,
        "marge_prozent": customer.marge_prozent,
        "min_volume_eur": customer.min_volume_eur,
        "max_volume_eur": customer.max_volume_eur,
        "tonalitaet": customer.tonalitaet,
        "created_at": customer.created_at.isoformat() if customer.created_at else None
    }


@router.put("/customers/{customer_id}")
def update_customer(customer_id: UUID, customer: CustomerUpdate, db: Session = Depends(get_db)):
    db_customer = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not db_customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    for field, value in customer.model_dump(exclude_unset=True).items():
        setattr(db_customer, field, value)
    db.commit()
    db.refresh(db_customer)
    return {
        "id": str(db_customer.id),
        "name": db_customer.name,
        "branche": db_customer.branche,
        "region": db_customer.region,
        "cpv_codes": db_customer.cpv_codes or [],
        "stundensatz_eur": db_customer.stundensatz_eur,
        "marge_prozent": db_customer.marge_prozent,
        "min_volume_eur": db_customer.min_volume_eur,
        "max_volume_eur": db_customer.max_volume_eur,
        "tonalitaet": db_customer.tonalitaet,
    }
