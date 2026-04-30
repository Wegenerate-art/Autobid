from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.services.digest import collect_digest_data, send_daily_digest

router = APIRouter()


@router.get("/digest/summary")
def digest_summary(db: Session = Depends(get_db)):
    data = collect_digest_data(db)
    return {
        "top_tenders": [
            {
                "id": str(tender.id),
                "title": tender.title,
                "match_score": tender.match_score,
                "status": tender.status,
            }
            for tender in data["top_tenders"]
        ],
        "top_matches": [
            {
                "id": str(match.id),
                "tender_id": str(match.tender_id),
                "business_id": str(match.business_id) if match.business_id else None,
                "fit_score": match.fit_score,
                "confidence": match.confidence,
                "recommendation": match.recommendation,
                "status": match.status,
            }
            for match in data["top_matches"]
        ],
        "new_tender_count": len(data["new_tenders"]),
        "deadline_count": len(data["deadline_tenders"]),
        "pipeline": data["pipeline"],
    }


@router.post("/digest/send")
def send_digest(dry_run: bool = False, db: Session = Depends(get_db)):
    return send_daily_digest(db, dry_run=dry_run)


@router.get("/digest/logs")
def digest_logs(db: Session = Depends(get_db)):
    logs = db.query(models.Digest).order_by(models.Digest.sent_at.desc()).limit(20).all()
    return {
        "digests": [
            {
                "id": str(log.id),
                "sent_at": log.sent_at.isoformat() if log.sent_at else None,
                "tender_count": log.tender_count,
                "top_tenders": [str(tender_id) for tender_id in (log.top_tenders or [])],
                "status": log.status,
                "error": log.error,
            }
            for log in logs
        ]
    }
