from app.tasks.celery_app import celery_app
from app.database import SessionLocal
from app import models
from app.scrapers.ted import TEDScraper
from app.services.digest import send_daily_digest
from app.services.self_healing import write_repair_packet
from app.services.tender_documents import download_and_store_tender_documents
from app.adk.workflows import draft_bids_for_pursue_matches, evaluate_tenders
from datetime import datetime, timedelta, timezone
import asyncio
import logging
from app.config import get_settings
from app.services.audit import persist_audit_payload

logger = logging.getLogger(__name__)


@celery_app.task(name="audit.write")
def write_audit_log_task(payload: dict) -> None:
    db = SessionLocal()
    try:
        persist_audit_payload(db, payload)
        db.commit()
    finally:
        db.close()


@celery_app.task
def prune_audit_log() -> dict:
    retention_days = get_settings().audit_retention_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    db = SessionLocal()
    try:
        deleted = db.query(models.AuditLog).filter(models.AuditLog.created_at < cutoff).delete(synchronize_session=False)
        db.commit()
        return {"deleted": deleted, "retention_days": retention_days}
    finally:
        db.close()

@celery_app.task
def run_ted_scraper():
    logger.info("Starting scheduled TED scraper run...")
    db = SessionLocal()
    try:
        scraper = TEDScraper()
        since = datetime.now() - timedelta(days=1)

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        tenders = loop.run_until_complete(scraper.fetch_new_tenders(since=since))
        loop.close()

        saved = 0
        skipped = 0
        documents_saved = 0
        for tender in tenders:
            existing = db.query(models.Tender).filter(
                models.Tender.external_id == tender.external_id
            ).first()
            if existing:
                skipped += 1
                continue
            db_tender = models.Tender(
                external_id=tender.external_id,
                portal_id=tender.portal_id,
                title=tender.title,
                vergabestelle=tender.vergabestelle,
                cpv_code=tender.cpv_code,
                volumen_eur=tender.volumen_eur,
                deadline=tender.deadline,
                url=tender.url,
                raw_data=tender.raw_data
            )
            db.add(db_tender)
            db.flush()
            documents_saved += loop.run_until_complete(download_and_store_tender_documents(db, db_tender, scraper))
            saved += 1

        db.commit()
        logger.info(f"Scraper complete: {saved} saved, {skipped} skipped, {documents_saved} documents saved")
        return {"saved": saved, "skipped": skipped, "documents_saved": documents_saved}
    except Exception as e:
        logger.error(f"Scraper failed: {e}")
        write_repair_packet(
            "scraper-ted",
            str(e),
            {"portal_id": "ted", "since": since.isoformat()},
        )
        raise
    finally:
        db.close()


@celery_app.task
def send_daily_digest_task():
    logger.info("Starting scheduled digest send...")
    db = SessionLocal()
    try:
        result = send_daily_digest(db)
        if result.get("status") == "failed":
            write_repair_packet("daily-digest", result.get("error", "unknown digest failure"), result)
        return result
    finally:
        db.close()


@celery_app.task
def run_adk_full_workflow():
    logger.info("Starting ADK full workflow...")
    db = SessionLocal()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        evaluation = evaluate_tenders(db)
        drafts = loop.run_until_complete(draft_bids_for_pursue_matches(db))
        result = {"evaluation": evaluation, "drafts": drafts, "real_submission_requires_approval": True}
        logger.info(f"ADK full workflow complete: {result}")
        return result
    except Exception as e:
        logger.error(f"ADK full workflow failed: {e}")
        write_repair_packet("adk-full-workflow", str(e), {})
        raise
    finally:
        loop.close()
        db.close()
