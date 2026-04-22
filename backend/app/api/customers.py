from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from pydantic import BaseModel
from typing import Optional, List

router = APIRouter()

class CustomerCreate(BaseModel):
    name: str
    branche: str
    region: str
    cpv_codes: Optional[List[str]] = []
    stundensatz_eur: Optional[float] = None
    marge_prozent: Optional[float] = None
    min_volume_eur: Optional[float] = None
    max_volume_eur: Optional[float] = None
    tonalitaet: Optional[str] = None

@router.get("/customers")
def get_customers(db: Session = Depends(get_db)):
    customers = db.query(models.Customer).all()
    return {"customers": [
        {
            "id": str(c.id),
            "name": c.name,
            "branche": c.branche,
            "region": c.region,
            "cpv_codes": c.cpv_codes or []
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
def get_customer(customer_id: str, db: Session = Depends(get_db)):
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
        "created_at": str(customer.created_at)
    }