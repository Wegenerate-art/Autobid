from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Query, Session

from app import models
from app.security import AuthContext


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
        return query.filter(False)
    return query.filter(models.Business.id.in_(business_ids))


def authorize_business_access(db: Session, auth: AuthContext | None, business_id: UUID | None) -> None:
    if business_id is None:
        return
    business_ids = visible_business_ids(db, auth)
    if business_ids is not None and business_id not in business_ids:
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
