from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional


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


def _legacy_customers_gone():
    raise HTTPException(
        status_code=410,
        detail="Customer profiles are legacy compatibility data. Use /businesses for all active profiles and decision workflows.",
    )


@router.get("/customers")
def get_customers():
    _legacy_customers_gone()


@router.post("/customers")
def create_customer(customer: CustomerCreate):
    _legacy_customers_gone()


@router.get("/customers/{customer_id}")
def get_customer(customer_id: UUID):
    _legacy_customers_gone()


@router.put("/customers/{customer_id}")
def update_customer(customer_id: UUID, customer: CustomerUpdate):
    _legacy_customers_gone()
