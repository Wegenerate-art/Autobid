from sqlalchemy import Column, ForeignKey, Integer, Numeric, Text, TIMESTAMP, ARRAY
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

class Bid(Base):
    __tablename__ = "bid"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tender_id = Column(UUID(as_uuid=True), ForeignKey("tender.id", ondelete="CASCADE"), nullable=False)
    status = Column(Text, default="draft")
    generated_text = Column(Text)
    pdf_path = Column(Text)
    docx_path = Column(Text)
    docx_filename = Column(Text)
    kalkulation = Column(JSONB)
    submitted_at = Column(TIMESTAMP(timezone=True))
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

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
