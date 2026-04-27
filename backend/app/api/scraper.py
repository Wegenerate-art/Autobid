from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from app.scrapers.ted import TEDScraper
from datetime import datetime, timedelta
from app.scrapers.bund import BundScraper

router = APIRouter()

@router.post("/scraper/run/ted")
async def run_ted_scraper(db: Session = Depends(get_db)):
    scraper = TEDScraper()
    since = datetime.now() - timedelta(days=7)
    tenders = await scraper.fetch_new_tenders(since=since)

    saved = 0
    skipped = 0
    for t in tenders:
        existing = db.query(models.Tender).filter(
            models.Tender.external_id == t.external_id
        ).first()
        if existing:
            skipped += 1
            continue
        db_tender = models.Tender(
            external_id=t.external_id,
            portal_id=t.portal_id,
            title=t.title,
            vergabestelle=t.vergabestelle,
            cpv_code=t.cpv_code,
            volumen_eur=t.volumen_eur,
            deadline=t.deadline,
            url=t.url,
            raw_data=t.raw_data
        )
        db.add(db_tender)
        saved += 1

    db.commit()
    return {
        "status": "complete",
        "tenders_found": len(tenders),
        "saved": saved,
        "skipped": skipped
    }

@router.post("/scraper/run/bund")
async def run_bund_scraper(db: Session = Depends(get_db)):
    scraper = BundScraper()
    since = datetime.now() - timedelta(days=7)
    tenders = await scraper.fetch_new_tenders(since)

    saved, skipped = 0, 0
    for t in tenders:
        existing = db.query(models.Tender).filter_by(external_id=t.external_id).first()
        if existing:
            skipped += 1
            continue
        db.add(models.Tender(
            external_id=t.external_id,
            portal_id=t.portal_id,
            title=t.title,
            vergabestelle=t.vergabestelle,
            cpv_code=t.cpv_code,
            volumen_eur=t.volumen_eur,
            deadline=t.deadline,
            url=t.url,
            raw_data=t.raw_data,
            status="new"
        ))
        saved += 1

    db.commit()
    return {
        "status": "complete",
        "tenders_found": len(tenders),
        "saved": saved,
        "skipped": skipped
    }
