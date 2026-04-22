from app.tasks.celery_app import celery_app
from app.database import SessionLocal
from app import models
from app.scrapers.ted import TEDScraper
from datetime import datetime, timedelta
import asyncio
import logging

logger = logging.getLogger(__name__)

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
                url=tender.url,
                raw_data=tender.raw_data
            )
            db.add(db_tender)
            saved += 1

        db.commit()
        logger.info(f"Scraper complete: {saved} saved, {skipped} skipped")
        return {"saved": saved, "skipped": skipped}
    except Exception as e:
        logger.error(f"Scraper failed: {e}")
        raise
    finally:
        db.close()