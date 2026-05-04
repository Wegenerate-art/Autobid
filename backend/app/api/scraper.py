from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app import models
from app.scrapers.ted import TEDScraper
from datetime import datetime, timedelta
from app.scrapers.bund import BundScraper
from app.services.tender_parser import build_parsed_data
from app.services.tender_documents import download_and_store_tender_documents
from app.security import AuthContext, require_user
from app.services.tenancy import require_any_role

router = APIRouter()


def _has_value(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def _merged_raw_data(existing_raw, incoming_raw) -> dict:
    existing = existing_raw if isinstance(existing_raw, dict) else {}
    incoming = incoming_raw if isinstance(incoming_raw, dict) else {}
    return {**existing, **incoming}


def _enrich_existing_tender(existing: models.Tender, incoming) -> bool:
    changed = False
    merged_raw = _merged_raw_data(existing.raw_data, incoming.raw_data)

    for field in ("vergabestelle", "cpv_code", "volumen_eur", "deadline", "url"):
        current = getattr(existing, field, None)
        replacement = getattr(incoming, field, None)
        if not _has_value(current) and _has_value(replacement):
            setattr(existing, field, replacement)
            changed = True

    if merged_raw != (existing.raw_data if isinstance(existing.raw_data, dict) else {}):
        existing.raw_data = merged_raw
        changed = True

    parsed = build_parsed_data(
        external_id=existing.external_id,
        portal_id=existing.portal_id,
        title=existing.title,
        vergabestelle=existing.vergabestelle,
        cpv_code=existing.cpv_code,
        volumen_eur=existing.volumen_eur,
        deadline=existing.deadline,
        url=existing.url,
        raw_data=existing.raw_data,
        parsed_data=existing.parsed_data,
    )
    if parsed != (existing.parsed_data if isinstance(existing.parsed_data, dict) else {}):
        existing.parsed_data = parsed
        changed = True

    return changed


@router.post("/scraper/run/ted")
async def run_ted_scraper(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    require_any_role(db, auth, min_role="admin")
    scraper = TEDScraper()
    since = datetime.now() - timedelta(days=7)
    tenders = await scraper.fetch_new_tenders(since=since)

    saved = 0
    enriched = 0
    skipped = 0
    documents_saved = 0
    for t in tenders:
        existing = db.query(models.Tender).filter(
            models.Tender.external_id == t.external_id
        ).first()
        if existing:
            if _enrich_existing_tender(existing, t):
                db.flush()
                documents_saved += await download_and_store_tender_documents(db, existing, scraper)
                enriched += 1
            else:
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
            raw_data=t.raw_data,
            parsed_data=build_parsed_data(
                external_id=t.external_id,
                portal_id=t.portal_id,
                title=t.title,
                vergabestelle=t.vergabestelle,
                cpv_code=t.cpv_code,
                volumen_eur=t.volumen_eur,
                deadline=t.deadline,
                url=t.url,
                raw_data=t.raw_data,
            ),
        )
        db.add(db_tender)
        db.flush()
        documents_saved += await download_and_store_tender_documents(db, db_tender, scraper)
        saved += 1

    db.commit()
    return {
        "status": "complete",
        "tenders_found": len(tenders),
        "saved": saved,
        "enriched": enriched,
        "skipped": skipped,
        "documents_saved": documents_saved,
    }

@router.post("/scraper/run/bund")
async def run_bund_scraper(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    require_any_role(db, auth, min_role="admin")
    scraper = BundScraper()
    since = datetime.now() - timedelta(days=7)
    tenders = await scraper.fetch_new_tenders(since)

    saved, enriched, skipped, documents_saved = 0, 0, 0, 0
    for t in tenders:
        existing = db.query(models.Tender).filter_by(external_id=t.external_id).first()
        if existing:
            if _enrich_existing_tender(existing, t):
                db.flush()
                documents_saved += await download_and_store_tender_documents(db, existing, scraper)
                enriched += 1
            else:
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
            raw_data=t.raw_data,
            parsed_data=build_parsed_data(
                external_id=t.external_id,
                portal_id=t.portal_id,
                title=t.title,
                vergabestelle=t.vergabestelle,
                cpv_code=t.cpv_code,
                volumen_eur=t.volumen_eur,
                deadline=t.deadline,
                url=t.url,
                raw_data=t.raw_data,
            ),
            status="new"
        )
        db.add(db_tender)
        db.flush()
        documents_saved += await download_and_store_tender_documents(db, db_tender, scraper)
        saved += 1

    db.commit()
    return {
        "status": "complete",
        "tenders_found": len(tenders),
        "saved": saved,
        "enriched": enriched,
        "skipped": skipped,
        "documents_saved": documents_saved,
    }
