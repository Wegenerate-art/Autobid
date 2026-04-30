import os

from app import models
from app.database import SessionLocal


def _split_csv(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def seed_business() -> dict:
    name = os.getenv("CUSTOMER_NAME", "").strip()
    branche = os.getenv("CUSTOMER_BRANCHE", "").strip()
    region = os.getenv("CUSTOMER_REGION", "").strip()
    if not name or not branche or not region:
        raise RuntimeError("CUSTOMER_NAME, CUSTOMER_BRANCHE, and CUSTOMER_REGION are required")

    cpv_codes = _split_csv(os.getenv("CUSTOMER_CPV_CODES"))
    db = SessionLocal()
    try:
        business = db.query(models.Business).filter(models.Business.name == name).first()
        if not business:
            business = models.Business(name=name, branche=branche, region=region)
            db.add(business)

        business.branche = branche
        business.region = region
        business.cpv_codes = cpv_codes
        business.stundensatz_eur = os.getenv("CUSTOMER_STUNDENSATZ_EUR") or None
        business.marge_prozent = os.getenv("CUSTOMER_MARGE_PROZENT") or None
        business.min_volume_eur = os.getenv("CUSTOMER_MIN_VOLUME_EUR") or None
        business.max_volume_eur = os.getenv("CUSTOMER_MAX_VOLUME_EUR") or None
        business.tonalitaet = os.getenv("CUSTOMER_TONALITAET", "Professional")
        business.served_regions = _split_csv(os.getenv("CUSTOMER_SERVED_REGIONS")) or [region]
        business.languages = _split_csv(os.getenv("CUSTOMER_LANGUAGES")) or ["German", "English"]
        business.certifications = []
        business.past_projects = []
        business.cpv_expertise = [
            {"code": code, "confidence": "medium", "experience_level": "configured", "verification_status": "assumed_unverified"}
            for code in cpv_codes
        ]
        business.team_capacity = {}
        business.required_licenses = []
        business.no_bid_rules = []

        db.commit()
        db.refresh(business)
        return {"business_id": str(business.id), "name": business.name}
    finally:
        db.close()


if __name__ == "__main__":
    print(seed_business())
