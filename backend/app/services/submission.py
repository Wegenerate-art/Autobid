from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models


async def run_submission_dry_run(db: Session, bid_id: UUID) -> models.SubmissionJob:
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    logs: list[dict] = [
        {"step": "load_bid", "status": "ok", "bid_id": str(bid.id)},
        {"step": "load_tender", "status": "ok", "tender_id": str(tender.id)},
        {"step": "approval_gate", "status": "ok", "would_submit": False},
    ]
    status = "complete"

    if not tender.url:
        logs.append({"step": "open_portal", "status": "skipped", "detail": "Tender has no URL"})
        status = "needs_review"
    else:
        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                response = await page.goto(tender.url, wait_until="domcontentloaded", timeout=30000)
                title = await page.title()
                upload_controls = await page.locator("input[type=file]").count()
                password_controls = await page.locator("input[type=password]").count()
                await browser.close()

            logs.append(
                {
                    "step": "open_portal",
                    "status": "ok",
                    "url": tender.url,
                    "http_status": response.status if response else None,
                    "page_title": title,
                }
            )
            logs.append(
                {
                    "step": "detect_submission_controls",
                    "status": "ok",
                    "upload_controls": upload_controls,
                    "password_controls": password_controls,
                    "would_submit": False,
                }
            )
        except Exception as exc:
            status = "failed"
            logs.append({"step": "dry_run_browser", "status": "failed", "detail": str(exc)})

    job = models.SubmissionJob(
        tender_id=tender.id,
        bid_id=bid.id,
        mode="dry_run",
        status=status,
        logs=logs,
        submitted_at=datetime.now(timezone.utc) if status == "complete" else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job
