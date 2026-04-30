import logging
from typing import Any

from fastapi import Request, Response
from sqlalchemy.orm import Session

from app import models
from app.config import get_settings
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


def persist_audit_payload(db: Session, payload: dict[str, Any]) -> None:
    db.add(models.AuditLog(**payload))


def _write_payload_sync(payload: dict[str, Any], db: Session | None = None) -> None:
    owns_session = db is None
    active_db = db or SessionLocal()
    try:
        persist_audit_payload(active_db, payload)
        active_db.commit()
    except Exception:
        if hasattr(active_db, "rollback"):
            active_db.rollback()
        logger.exception("Failed to write audit log")
    finally:
        if owns_session:
            active_db.close()


def _dispatch_audit_payload(payload: dict[str, Any], db: Session | None = None) -> None:
    if get_settings().audit_async_enabled:
        try:
            from app.tasks.tasks import write_audit_log_task

            write_audit_log_task.delay(payload)
            return
        except Exception:
            logger.exception("Failed to enqueue audit log; falling back to synchronous write")
    _write_payload_sync(payload, db=db)


def write_audit_log(request: Request, response: Response) -> None:
    if not should_audit(request):
        return

    actor_id, actor_session_id = _actor_payload(request)
    _dispatch_audit_payload(
        {
            "actor_id": actor_id,
            "actor_session_id": actor_session_id,
            "action": f"{request.method.upper()} {request.url.path}",
            "method": request.method.upper(),
            "path": request.url.path,
            "status_code": response.status_code,
            "metadata_json": _audit_metadata(request, response),
        }
    )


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
    _dispatch_audit_payload(
        {
            "actor_id": actor_id,
            "actor_session_id": actor_session_id,
            "action": action,
            "method": "EVENT",
            "path": action,
            "status_code": status_code,
            "metadata_json": metadata or {},
        },
        db=db,
    )
