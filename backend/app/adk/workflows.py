import os
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.bids import generate_bid_draft
from app.services.qualification import assess_tender_qualification
from app.services.submission import run_submission_dry_run


OPEN_TENDER_STATUSES = {"new", "reviewed"}


def _match_status(recommendation: str) -> str:
    if recommendation == "PURSUE":
        return "ready_for_draft"
    if recommendation == "CONSIDER":
        return "review_only"
    return "skipped"


def _reasoning(qualification: dict) -> str:
    gaps = qualification.get("qualification_gaps") or []
    evidence = qualification.get("evidence") or []
    missing = qualification.get("missing_requirements") or []
    if gaps:
        return " ".join(gaps)
    if evidence:
        return " ".join(evidence)
    if missing:
        return " ".join(missing)
    return "Deterministic qualification completed."


def _upsert_match(db: Session, tender: models.Tender, business: models.Business, qualification: dict) -> models.TenderMatch:
    match = (
        db.query(models.TenderMatch)
        .filter(models.TenderMatch.tender_id == tender.id, models.TenderMatch.business_id == business.id)
        .first()
    )
    if not match:
        match = models.TenderMatch(
            tender_id=tender.id,
            business_id=business.id,
            customer_id=None,
        )
        db.add(match)

    match.business_id = business.id
    match.customer_id = None
    match.fit_score = qualification["fit_score"]
    match.confidence = qualification["confidence"]
    match.recommendation = qualification["recommendation"]
    match.reasoning = _reasoning(qualification)
    match.qualification = qualification
    match.status = _match_status(qualification["recommendation"])
    match.updated_at = datetime.now(timezone.utc)
    return match


def _match_payload(match: models.TenderMatch, tender: models.Tender | None, business: models.Business | None) -> dict:
    return {
        "id": str(match.id),
        "tender_id": str(match.tender_id),
        "tender_title": tender.title if tender else None,
        "tender_status": tender.status if tender else None,
        "business_id": str(match.business_id) if match.business_id else None,
        "business": business.name if business else None,
        "fit_score": match.fit_score,
        "confidence": match.confidence,
        "recommendation": match.recommendation,
        "reasoning": match.reasoning,
        "qualification": match.qualification or {},
        "status": match.status,
        "created_at": match.created_at.isoformat() if match.created_at else None,
        "updated_at": match.updated_at.isoformat() if match.updated_at else None,
    }


def evaluate_tenders(db: Session) -> dict:
    tenders = db.query(models.Tender).filter(models.Tender.status.in_(OPEN_TENDER_STATUSES)).all()
    businesses = db.query(models.Business).all()
    matches: list[models.TenderMatch] = []
    best_scores: dict[UUID, int] = {}

    for tender in tenders:
        for business in businesses:
            qualification = assess_tender_qualification(business, tender)
            match = _upsert_match(db, tender, business, qualification)
            matches.append(match)
            best_scores[tender.id] = max(best_scores.get(tender.id, 0), qualification["fit_score"])

    for tender in tenders:
        if tender.id in best_scores:
            tender.match_score = best_scores[tender.id]

    db.commit()
    for match in matches:
        db.refresh(match)
    return {"evaluated_tenders": len(tenders), "businesses": len(businesses), "matches": len(matches)}


async def draft_bids_for_pursue_matches(db: Session) -> dict:
    threshold = int(os.getenv("ADK_AUTO_DRAFT_MIN_SCORE", "75"))
    matches = (
        db.query(models.TenderMatch)
        .filter(
            models.TenderMatch.recommendation == "PURSUE",
            models.TenderMatch.fit_score >= threshold,
            models.TenderMatch.business_id.isnot(None),
            models.TenderMatch.status.in_(["ready_for_draft", "evaluated"]),
        )
        .order_by(models.TenderMatch.fit_score.desc(), models.TenderMatch.confidence.desc())
        .all()
    )

    drafted = []
    skipped = 0
    for match in matches:
        existing = (
            db.query(models.Bid)
            .filter(models.Bid.tender_id == match.tender_id, models.Bid.business_id == match.business_id)
            .first()
        )
        if existing:
            match.status = "drafted"
            skipped += 1
            continue

        tender = db.query(models.Tender).filter(models.Tender.id == match.tender_id).first()
        business = db.query(models.Business).filter(models.Business.id == match.business_id).first()
        if not tender or not business:
            match.status = "needs_review"
            skipped += 1
            continue

        bid = await generate_bid_draft(db, tender, business, status="draft")
        match.status = "drafted"
        drafted.append({"bid_id": str(bid.id), "match_id": str(match.id)})

    db.commit()
    return {"drafted": drafted, "skipped": skipped, "threshold": threshold}


async def submission_dry_run_workflow(db: Session, bid_id: UUID) -> dict:
    job = await run_submission_dry_run(db, bid_id)
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if bid and bid.business_id:
        match = (
            db.query(models.TenderMatch)
            .filter(models.TenderMatch.tender_id == bid.tender_id, models.TenderMatch.business_id == bid.business_id)
            .first()
        )
        if match:
            match.status = "dry_run_complete" if job.status == "complete" else "needs_review"
            db.commit()
    return {"submission_job_id": str(job.id), "status": job.status, "logs": job.logs or []}


def approve_submission(db: Session, bid_id: UUID) -> dict:
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    bid.status = "approved_for_submission"
    if bid.business_id:
        match = (
            db.query(models.TenderMatch)
            .filter(models.TenderMatch.tender_id == bid.tender_id, models.TenderMatch.business_id == bid.business_id)
            .first()
        )
        if match:
            match.status = "submission_approved"
    db.commit()
    return {
        "bid_id": str(bid.id),
        "status": bid.status,
        "would_submit": False,
        "approval_required_for_real_submit": True,
    }


def list_matches(db: Session, business_ids: list[UUID] | None = None) -> dict:
    if business_ids == []:
        matches = []
    else:
        query = db.query(models.TenderMatch)
        if business_ids is not None:
            query = query.filter(models.TenderMatch.business_id.in_(business_ids))
        matches = (
            query
            .order_by(models.TenderMatch.fit_score.desc(), models.TenderMatch.confidence.desc(), models.TenderMatch.updated_at.desc())
            .all()
        )
    tender_ids = [match.tender_id for match in matches]
    business_ids = [match.business_id for match in matches if match.business_id]
    tenders = {
        tender.id: tender
        for tender in db.query(models.Tender).filter(models.Tender.id.in_(tender_ids)).all()
    } if tender_ids else {}
    businesses = {
        business.id: business
        for business in db.query(models.Business).filter(models.Business.id.in_(business_ids)).all()
    } if business_ids else {}
    return {"matches": [_match_payload(match, tenders.get(match.tender_id), businesses.get(match.business_id)) for match in matches]}
