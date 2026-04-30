import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models


def dashboard_link(path: str = "") -> str:
    base_url = os.getenv("DASHBOARD_BASE_URL", "http://localhost:3000").rstrip("/")
    return f"{base_url}{path}"


def collect_digest_data(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=24)
    deadline_until = now + timedelta(hours=72)

    top_tenders = (
        db.query(models.Tender)
        .filter(models.Tender.match_score >= 80)
        .order_by(models.Tender.match_score.desc(), models.Tender.created_at.desc())
        .limit(3)
        .all()
    )
    top_matches = (
        db.query(models.TenderMatch)
        .filter(models.TenderMatch.recommendation == "PURSUE")
        .order_by(models.TenderMatch.fit_score.desc(), models.TenderMatch.confidence.desc())
        .limit(5)
        .all()
    )
    new_tenders = (
        db.query(models.Tender)
        .filter(models.Tender.created_at >= since)
        .order_by(models.Tender.created_at.desc())
        .all()
    )
    deadline_tenders = (
        db.query(models.Tender)
        .filter(models.Tender.deadline.isnot(None), models.Tender.deadline <= deadline_until)
        .order_by(models.Tender.deadline.asc())
        .all()
    )
    pipeline = {
        status: count
        for status, count in db.query(models.Tender.status, func.count(models.Tender.id))
        .group_by(models.Tender.status)
        .all()
    }
    return {
        "top_tenders": top_tenders,
        "top_matches": top_matches,
        "new_tenders": new_tenders,
        "deadline_tenders": deadline_tenders,
        "pipeline": pipeline,
    }


def render_digest_html(data: dict) -> str:
    def tender_item(tender: models.Tender) -> str:
        score = f"{tender.match_score}/100" if tender.match_score is not None else "not scored"
        return (
            f"<li><strong>{tender.title}</strong><br>"
            f"<span>{tender.vergabestelle or 'Unknown buyer'} · {score}</span><br>"
            f"<a href=\"{dashboard_link(f'/tenders/{tender.id}')}\">Open details</a></li>"
        )

    top = "".join(tender_item(t) for t in data["top_tenders"]) or "<li>No high-match tenders today.</li>"
    match_lines = "".join(
        f"<li>{match.fit_score}/100 · {match.recommendation} · {match.status}</li>"
        for match in data.get("top_matches", [])
    ) or "<li>No client-specific matches yet.</li>"
    new = "".join(tender_item(t) for t in data["new_tenders"]) or "<li>No new tenders in the last 24 hours.</li>"
    deadlines = "".join(tender_item(t) for t in data["deadline_tenders"]) or "<li>No deadlines in the next 72 hours.</li>"
    pipeline = "".join(
        f"<li>{status}: {count}</li>" for status, count in sorted(data["pipeline"].items())
    ) or "<li>No pipeline activity yet.</li>"
    return f"""
    <html>
      <body style="font-family: Arial, sans-serif; color: #111827;">
        <h1>AutoBid Daily Digest</h1>
        <h2>Top Matches</h2><ol>{top}</ol>
        <h2>Client-Specific ADK Matches</h2><ol>{match_lines}</ol>
        <h2>New Tenders</h2><ul>{new}</ul>
        <h2>Deadlines In The Next 72 Hours</h2><ul>{deadlines}</ul>
        <h2>Pipeline</h2><ul>{pipeline}</ul>
        <p><a href="{dashboard_link()}">Open dashboard</a></p>
      </body>
    </html>
    """


def render_digest_text(data: dict) -> str:
    lines = ["AutoBid Daily Digest", "", "Top Matches:"]
    lines.extend(f"- {t.title} ({t.match_score or 'not scored'})" for t in data["top_tenders"])
    lines.extend(["", "Client-Specific ADK Matches:"])
    lines.extend(f"- {m.fit_score}/100 {m.recommendation} {m.status}" for m in data.get("top_matches", []))
    lines.extend(["", "New Tenders:"])
    lines.extend(f"- {t.title}" for t in data["new_tenders"])
    lines.extend(["", "Deadlines In The Next 72 Hours:"])
    lines.extend(f"- {t.title}" for t in data["deadline_tenders"])
    lines.extend(["", f"Dashboard: {dashboard_link()}"])
    return "\n".join(lines)


def send_daily_digest(db: Session, dry_run: bool = False) -> dict:
    data = collect_digest_data(db)
    top_ids = [tender.id for tender in data["top_tenders"]]
    log = models.Digest(
        tender_count=len(data["new_tenders"]),
        top_tenders=top_ids,
        status="dry_run" if dry_run else "pending",
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    html = render_digest_html(data)
    text = render_digest_text(data)
    if dry_run:
        return {"digest_id": str(log.id), "status": "dry_run", "html": html, "text": text}

    api_key = os.getenv("RESEND_API_KEY", "")
    from_email = os.getenv("DIGEST_FROM_EMAIL", "")
    to_email = os.getenv("DIGEST_TO_EMAIL", "")
    if not api_key or not from_email or not to_email:
        log.status = "failed"
        log.error = "RESEND_API_KEY, DIGEST_FROM_EMAIL, and DIGEST_TO_EMAIL are required"
        db.commit()
        return {"digest_id": str(log.id), "status": "failed", "error": log.error}

    try:
        import resend

        resend.api_key = api_key
        resend.Emails.send(
            {
                "from": from_email,
                "to": [to_email],
                "subject": "AutoBid Daily Digest",
                "html": html,
                "text": text,
            }
        )
        log.status = "sent"
        db.commit()
        return {"digest_id": str(log.id), "status": "sent"}
    except Exception as exc:
        log.status = "failed"
        log.error = str(exc)
        db.commit()
        return {"digest_id": str(log.id), "status": "failed", "error": log.error}
