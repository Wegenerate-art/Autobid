from sqlalchemy import Column, ForeignKey, Index, Integer, Numeric, Text, TIMESTAMP, ARRAY, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
import uuid
from app.database import Base

class Customer(Base):
    __tablename__ = "customer"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(Text, nullable=False)
    branche = Column(Text, nullable=False)
    region = Column(Text, nullable=False)
    cpv_codes = Column(ARRAY(Text))
    stundensatz_eur = Column(Numeric(10, 2))
    marge_prozent = Column(Numeric(5, 2))
    min_volume_eur = Column(Numeric(12, 2))
    max_volume_eur = Column(Numeric(12, 2))
    tonalitaet = Column(Text)
    referenzen = Column(JSONB)
    zertifikate = Column(JSONB)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

class Business(Base):
    __tablename__ = "business"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    legacy_customer_id = Column(UUID(as_uuid=True), ForeignKey("customer.id", ondelete="SET NULL"), unique=True)
    name = Column(Text, nullable=False)
    branche = Column(Text, nullable=False)
    region = Column(Text, nullable=False)
    cpv_codes = Column(ARRAY(Text))
    stundensatz_eur = Column(Numeric(10, 2))
    marge_prozent = Column(Numeric(5, 2))
    min_volume_eur = Column(Numeric(12, 2))
    max_volume_eur = Column(Numeric(12, 2))
    tonalitaet = Column(Text)
    referenzen = Column(JSONB)
    zertifikate = Column(JSONB)
    certifications = Column(JSONB)
    past_projects = Column(JSONB)
    served_regions = Column(ARRAY(Text))
    cpv_expertise = Column(JSONB)
    team_capacity = Column(JSONB)
    languages = Column(ARRAY(Text))
    required_licenses = Column(JSONB)
    no_bid_rules = Column(JSONB)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class BusinessMembership(Base):
    __tablename__ = "business_membership"
    __table_args__ = (
        UniqueConstraint("business_id", "actor_id", name="uq_business_membership_business_actor"),
        Index("ix_business_membership_actor", "actor_id"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    business_id = Column(UUID(as_uuid=True), ForeignKey("business.id", ondelete="CASCADE"), nullable=False)
    actor_id = Column(Text, nullable=False)
    role = Column(Text, nullable=False, default="member")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class Tender(Base):
    __tablename__ = "tender"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_id = Column(Text, unique=True, nullable=False)
    portal_id = Column(Text, nullable=False)
    title = Column(Text, nullable=False)
    vergabestelle = Column(Text)
    cpv_code = Column(Text)
    volumen_eur = Column(Numeric(12, 2))
    deadline = Column(TIMESTAMP(timezone=True))
    url = Column(Text)
    raw_data = Column(JSONB)
    parsed_data = Column(JSONB)
    match_score = Column(Integer)
    status = Column(Text, default="new")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class TenderDocument(Base):
    __tablename__ = "tender_document"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id = Column(UUID(as_uuid=True), ForeignKey("tender.id", ondelete="CASCADE"), nullable=False)
    source_url = Column(Text)
    filename = Column(Text, nullable=False)
    content_type = Column(Text)
    storage_path = Column(Text, nullable=False)
    size_bytes = Column(Integer, nullable=False)
    sha256 = Column(Text, nullable=False)
    status = Column(Text, default="downloaded")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

class Bid(Base):
    __tablename__ = "bid"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id = Column(UUID(as_uuid=True), ForeignKey("tender.id", ondelete="CASCADE"), nullable=False)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customer.id", ondelete="SET NULL"))
    business_id = Column(UUID(as_uuid=True), ForeignKey("business.id", ondelete="SET NULL"))
    status = Column(Text, default="draft")
    generated_text = Column(Text)
    pdf_path = Column(Text)
    docx_path = Column(Text)
    docx_filename = Column(Text)
    kalkulation = Column(JSONB)
    submitted_at = Column(TIMESTAMP(timezone=True))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

class TenderMatch(Base):
    __tablename__ = "tender_match"
    __table_args__ = (
        UniqueConstraint("tender_id", "customer_id", name="uq_tender_match_tender_customer"),
        UniqueConstraint("tender_id", "business_id", name="uq_tender_match_tender_business"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id = Column(UUID(as_uuid=True), ForeignKey("tender.id", ondelete="CASCADE"), nullable=False)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customer.id", ondelete="CASCADE"))
    business_id = Column(UUID(as_uuid=True), ForeignKey("business.id", ondelete="CASCADE"))
    fit_score = Column(Integer, nullable=False)
    confidence = Column(Integer, nullable=False)
    recommendation = Column(Text, nullable=False)
    reasoning = Column(Text)
    qualification = Column(JSONB)
    status = Column(Text, default="evaluated")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())

class Digest(Base):
    __tablename__ = "digest"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sent_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    tender_count = Column(Integer, default=0)
    top_tenders = Column(ARRAY(UUID(as_uuid=True)))
    status = Column(Text, default="pending")
    error = Column(Text)

class SubmissionJob(Base):
    __tablename__ = "submission_job"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id = Column(UUID(as_uuid=True), ForeignKey("tender.id", ondelete="CASCADE"), nullable=False)
    bid_id = Column(UUID(as_uuid=True), ForeignKey("bid.id", ondelete="CASCADE"), nullable=False)
    mode = Column(Text, default="dry_run")
    status = Column(Text, default="pending")
    logs = Column(JSONB)
    submitted_at = Column(TIMESTAMP(timezone=True))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_actor_id_created", "actor_id", "created_at"),
        Index("ix_audit_log_action_created", "action", "created_at"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    actor_id = Column(Text)
    actor_session_id = Column(Text)
    action = Column(Text, nullable=False)
    method = Column(Text, nullable=False)
    path = Column(Text, nullable=False)
    status_code = Column(Integer)
    metadata_json = Column(JSONB)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
