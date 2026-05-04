from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Query, Session

from app import models
from app.security import AuthContext


ROLE_RANK = {"member": 0, "admin": 1, "owner": 2}


def visible_business_ids(db: Session, auth: AuthContext | None) -> list[UUID] | None:
    """Return scoped business ids, or None when the install has no memberships yet."""
    if not auth or auth.user_id == "dev-anonymous":
        return None
    first_membership = db.query(models.BusinessMembership).first()
    if not first_membership:
        return None
    memberships = (
        db.query(models.BusinessMembership)
        .filter(models.BusinessMembership.actor_id == auth.user_id)
        .all()
    )
    return [membership.business_id for membership in memberships]


def scope_business_query(query: Query, db: Session, auth: AuthContext | None) -> Query:
    business_ids = visible_business_ids(db, auth)
    if business_ids is None:
        return query
    if not business_ids:
        return query.filter(models.Business.id.is_(None))
    return query.filter(models.Business.id.in_(business_ids))


def authorize_business_access(db: Session, auth: AuthContext | None, business_id: UUID | None) -> None:
    if business_id is None:
        return
    business_ids = visible_business_ids(db, auth)
    if business_ids is not None and business_id not in business_ids:
        raise HTTPException(status_code=404, detail="Business not found")


def has_any_role(db: Session, auth: AuthContext | None, min_role: str = "member") -> bool:
    if not auth:
        return False
    if auth.user_id == "dev-anonymous":
        return True
    first_membership = db.query(models.BusinessMembership).first()
    if not first_membership:
        return True
    min_rank = ROLE_RANK[min_role]
    memberships = (
        db.query(models.BusinessMembership)
        .filter(models.BusinessMembership.actor_id == auth.user_id)
        .all()
    )
    return any(ROLE_RANK.get(membership.role, -1) >= min_rank for membership in memberships)


def require_any_role(db: Session, auth: AuthContext | None, min_role: str = "admin") -> None:
    if has_any_role(db, auth, min_role=min_role):
        return
    raise HTTPException(status_code=403, detail=f"{min_role.title()} access is required")


def can_create_business(db: Session, auth: AuthContext | None) -> bool:
    return has_any_role(db, auth, min_role="admin")


def require_role(db: Session, auth: AuthContext | None, business_id: UUID | None, min_role: str = "member") -> None:
    if business_id is None:
        raise HTTPException(status_code=404, detail="Business not found")
    if not auth or auth.user_id == "dev-anonymous":
        return
    first_membership = db.query(models.BusinessMembership).first()
    if not first_membership:
        return
    membership = (
        db.query(models.BusinessMembership)
        .filter(
            models.BusinessMembership.business_id == business_id,
            models.BusinessMembership.actor_id == auth.user_id,
        )
        .first()
    )
    if not membership or ROLE_RANK.get(membership.role, -1) < ROLE_RANK[min_role]:
        raise HTTPException(status_code=404, detail="Business not found")


def create_owner_membership(db: Session, auth: AuthContext | None, business_id: UUID) -> None:
    if not auth or auth.user_id == "dev-anonymous":
        return
    existing = (
        db.query(models.BusinessMembership)
        .filter(
            models.BusinessMembership.business_id == business_id,
            models.BusinessMembership.actor_id == auth.user_id,
        )
        .first()
    )
    if existing:
        return
    db.add(models.BusinessMembership(business_id=business_id, actor_id=auth.user_id, role="owner"))
