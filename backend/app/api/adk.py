from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.adk.agents import AGENT_SPECS, adk_available
from app.adk.workflows import (
    approve_submission,
    draft_bids_for_pursue_matches,
    evaluate_tenders,
    list_matches,
    submission_dry_run_workflow,
)
from app.database import get_db
from app.security import AuthContext, require_user
from app.services.audit import add_domain_event
from app import models
from app.services.tenancy import authorize_business_access, visible_business_ids

router = APIRouter(prefix="/adk", tags=["adk"])


@router.get("/agents")
def get_adk_agents():
    return {
        "adk_available": adk_available(),
        "agents": [agent.__dict__ for agent in AGENT_SPECS],
    }


@router.get("/matches")
def get_matches(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    result = list_matches(db)
    business_ids = visible_business_ids(db, auth)
    if business_ids is None:
        return result
    allowed = {str(business_id) for business_id in business_ids}
    result["matches"] = [match for match in result["matches"] if match.get("business_id") in allowed]
    return result


@router.post("/workflows/evaluate-tenders")
def run_evaluate_tenders(db: Session = Depends(get_db)):
    return evaluate_tenders(db)


@router.post("/workflows/draft-bids")
async def run_draft_bids(db: Session = Depends(get_db)):
    return await draft_bids_for_pursue_matches(db)


@router.post("/workflows/submission-dry-run/{bid_id}")
async def run_submission_review(
    bid_id: UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    authorize_business_access(db, auth, bid.business_id if bid else None)
    result = await submission_dry_run_workflow(db, bid_id)
    add_domain_event(
        db,
        action="submission_dry_run",
        auth=auth,
        metadata={
            "bid_id": str(bid_id),
            "submission_job_id": result.get("submission_job_id"),
            "status": result.get("status"),
        },
    )
    return result


@router.post("/approvals/{bid_id}/approve-submission")
def approve_bid_submission(
    bid_id: UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    authorize_business_access(db, auth, bid.business_id if bid else None)
    result = approve_submission(db, bid_id)
    add_domain_event(
        db,
        action="submission_approved",
        auth=auth,
        metadata={
            "bid_id": result.get("bid_id"),
            "status": result.get("status"),
            "would_submit": result.get("would_submit"),
            "approval_required_for_real_submit": result.get("approval_required_for_real_submit"),
        },
    )
    return result
