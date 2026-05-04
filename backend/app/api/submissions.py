from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.security import AuthContext, require_user
from app.services.audit import add_domain_event
from app.services.submission import run_submission_dry_run
from app.services.tenancy import authorize_business_access, require_role, visible_business_ids

router = APIRouter()


@router.post("/submissions/dry-run/{bid_id}")
async def dry_run_submission(
    bid_id: UUID,
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(require_user),
):
    bid = db.query(models.Bid).filter(models.Bid.id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="Bid not found")
    if not bid.business_id:
        raise HTTPException(status_code=404, detail="Bid is not linked to a business")
    authorize_business_access(db, auth, bid.business_id)
    require_role(db, auth, bid.business_id, min_role="admin")
    job = await run_submission_dry_run(db, bid_id)
    add_domain_event(
        db,
        action="submission_dry_run",
        auth=auth,
        metadata={
            "bid_id": str(bid_id),
            "submission_job_id": str(job.id),
            "status": job.status,
        },
    )
    return {"submission_job_id": str(job.id), "status": job.status, "logs": job.logs or []}


@router.get("/submissions")
def list_submissions(db: Session = Depends(get_db), auth: AuthContext = Depends(require_user)):
    query = db.query(models.SubmissionJob)
    business_ids = visible_business_ids(db, auth)
    if business_ids is not None:
        if not business_ids:
            return {"submissions": []}
        scoped_bid_ids = db.query(models.Bid.id).filter(models.Bid.business_id.in_(business_ids)).subquery()
        query = query.filter(models.SubmissionJob.bid_id.in_(scoped_bid_ids))
    jobs = query.order_by(models.SubmissionJob.created_at.desc()).limit(50).all()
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
