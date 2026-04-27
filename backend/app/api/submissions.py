from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.database import get_db

router = APIRouter()


@router.post("/submissions/dry-run/{bid_id}")
async def dry_run_submission(bid_id: UUID, db: Session = Depends(get_db)):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    tender = db.query(models.Tender).filter(models.Tender.id == bid.tender_id).first()
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    logs: list[dict] = [
        {"step": "load_bid", "status": "ok", "bid_id": str(bid.id)},
        {"step": "load_tender", "status": "ok", "tender_id": str(tender.id)},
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
    return {"submission_job_id": str(job.id), "status": status, "logs": logs}


@router.get("/submissions")
def list_submissions(db: Session = Depends(get_db)):
    jobs = db.query(models.SubmissionJob).order_by(models.SubmissionJob.created_at.desc()).limit(50).all()
    return {
        "submissions": [
            {
                "id": str(job.id),
                "tender_id": str(job.tender_id),
                "bid_id": str(job.bid_id),
                "mode": job.mode,
                "status": job.status,
                "logs": job.logs or [],
                "created_at": job.created_at.isoformat() if job.created_at else None,
            }
            for job in jobs
        ]
    }
