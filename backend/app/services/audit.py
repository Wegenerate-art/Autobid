import logging
from typing import Any

from fastapi import Request, Response
from sqlalchemy.orm import Session

from app import models
from app.database import SessionLocal
from app.security import AuthContext


logger = logging.getLogger(__name__)
AUDITED_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _actor_payload(request: Request) -> tuple[str | None, str | None]:
    auth = getattr(request.state, "auth", None)
    if not auth:
        return None, None
    return getattr(auth, "user_id", None), getattr(auth, "session_id", None)


def _audit_metadata(request: Request, response: Response) -> dict[str, Any]:
    return {
        "query": str(request.url.query) if request.url.query else None,
        "client": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
        "status_family": f"{response.status_code // 100}xx",
    }


def should_audit(request: Request) -> bool:
    if request.method.upper() not in AUDITED_METHODS:
        return False
    return request.url.path not in {"/", "/health"}


def write_audit_log(request: Request, response: Response) -> None:
    if not should_audit(request):
        return

    actor_id, actor_session_id = _actor_payload(request)
    db = SessionLocal()
    try:
        db.add(
            models.AuditLog(
                actor_id=actor_id,
                actor_session_id=actor_session_id,
                action=f"{request.method.upper()} {request.url.path}",
                method=request.method.upper(),
                path=request.url.path,
                status_code=response.status_code,
                metadata_json=_audit_metadata(request, response),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Failed to write audit log")
    finally:
        db.close()


def add_domain_event(
    db: Session,
    *,
    action: str,
    auth: AuthContext | None = None,
    metadata: dict[str, Any] | None = None,
    status_code: int = 200,
) -> None:
    actor_id = getattr(auth, "user_id", None)
    actor_session_id = getattr(auth, "session_id", None)
    try:
        db.add(
            models.AuditLog(
                actor_id=actor_id,
                actor_session_id=actor_session_id,
                action=action,
                method="EVENT",
                path=action,
                status_code=status_code,
                metadata_json=metadata or {},
            )
        )
        db.commit()
    except Exception:
        if hasattr(db, "rollback"):
            db.rollback()
        logger.exception("Failed to write domain audit event: %s", action)
