import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy.orm import Session

from app import models


TENDER_DOCUMENT_DIR = Path(os.getenv("TENDER_DOCUMENT_DIR", "/data/tenders"))


@dataclass
class TenderDocumentAsset:
    content: bytes
    filename: str
    source_url: str | None = None
    content_type: str | None = None


def safe_document_filename(value: str, fallback: str = "document.bin") -> str:
    name = Path(urlparse(value).path).name if "://" in value else value
    name = name.split("?")[0].strip() or fallback
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip(".-")
    return cleaned[:120] or fallback


def _document_dir(tender_id: UUID) -> Path:
    return TENDER_DOCUMENT_DIR / str(tender_id)


def store_tender_document(db: Session, tender: models.Tender, asset: TenderDocumentAsset) -> models.TenderDocument | None:
    digest = hashlib.sha256(asset.content).hexdigest()
    existing = (
        db.query(models.TenderDocument)
        .filter(models.TenderDocument.tender_id == tender.id, models.TenderDocument.sha256 == digest)
        .first()
    )
    if existing:
        return None

    directory = _document_dir(tender.id)
    directory.mkdir(parents=True, exist_ok=True)
    filename = safe_document_filename(asset.filename or asset.source_url or "document.bin")
    path = directory / filename
    if path.exists():
        path = directory / f"{digest[:12]}-{filename}"
    path.write_bytes(asset.content)

    document = models.TenderDocument(
        tender_id=tender.id,
        source_url=asset.source_url,
        filename=path.name,
        content_type=asset.content_type,
        storage_path=str(path),
        size_bytes=len(asset.content),
        sha256=digest,
        status="downloaded",
    )
    db.add(document)
    return document


async def download_and_store_tender_documents(db: Session, tender: models.Tender, scraper) -> int:
    downloader = getattr(scraper, "download_document_assets", None)
    if not downloader:
        return 0

    assets = await downloader(tender.raw_data or {})
    saved = 0
    for asset in assets:
        if store_tender_document(db, tender, asset):
            saved += 1
    return saved
