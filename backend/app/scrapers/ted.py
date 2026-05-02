import httpx
import asyncio
from datetime import datetime
from typing import List
from urllib.parse import urlparse
from app.scrapers.base import BaseScraper, TenderRaw
from app.services.scraper_policy import SCRAPER_USER_AGENT, can_fetch_url_async
from app.services.tender_enrichment import extract_structured_hints, html_to_text
from app.services.tender_documents import TenderDocumentAsset, safe_document_filename

class TEDScraper(BaseScraper):
    portal_id = "ted"
    portal_name = "TED - Tenders Electronic Daily (EU)"
    base_url = "https://api.ted.europa.eu/v3"

    def _extract_text(self, field_value, fallback=""):
        """Extract text from TED v3 multilingual field {lang: [list]} format."""
        if not field_value:
            return fallback
        if isinstance(field_value, str):
            return field_value
        if isinstance(field_value, dict):
            # Try English first, then German, then first available language
            for lang in ["eng", "deu", "fra", "ENG", "DEU", "FRA"]:
                if lang in field_value:
                    val = field_value[lang]
                    if isinstance(val, list) and val:
                        return val[0]
                    if isinstance(val, str):
                        return val
            # Fall back to first available language
            for val in field_value.values():
                if isinstance(val, list) and val:
                    return val[0]
                if isinstance(val, str):
                    return val
        return fallback

    async def fetch_new_tenders(self, since: datetime) -> List[TenderRaw]:
        since_str = since.strftime("%Y%m%d")
        payload = {
            "query": f"PD>={since_str}",
            "fields": [
                "identifier-part",
                "BT-21-Lot",
                "BT-24-Lot",
                "organisation-name-buyer",
                "classification-cpv"
            ],
            "limit": 25,
            "page": 1,
            "onlyLatestVersions": True
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.base_url}/notices/search",
                json=payload,
                headers=headers
            )
            response.raise_for_status()
            data = response.json()

        tenders = []
        detail_headers = {"User-Agent": SCRAPER_USER_AGENT}
        async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=detail_headers) as detail_client:
            for index, notice in enumerate(data.get("notices", [])):
                pub_number = notice.get("publication-number", "")
                links = notice.get("links", {})
                html_links = links.get("html", {})
                url = html_links.get("ENG", html_links.get(
                    next(iter(html_links), ""), ""))

                title = self._extract_text(
                    notice.get("BT-21-Lot"),
                    fallback=f"TED Notice {pub_number}"
                )
                vergabestelle = self._extract_text(
                    notice.get("organisation-name-buyer")
                ) or None
                raw_data = dict(notice)
                detail_text = ""
                if url and await can_fetch_url_async(url):
                    if index:
                        await asyncio.sleep(1.0)
                    try:
                        detail_response = await detail_client.get(url)
                        detail_response.raise_for_status()
                        detail_text = html_to_text(detail_response.text)
                        if detail_text:
                            raw_data["detail_text"] = detail_text
                    except httpx.HTTPError:
                        detail_text = ""

                enrichment = extract_structured_hints(
                    " ".join(
                        part for part in [
                            str(title or ""),
                            self._extract_text(notice.get("BT-24-Lot")),
                            detail_text,
                        ]
                        if part
                    ),
                    portal_id=self.portal_id,
                    url=url,
                )
                if enrichment:
                    raw_data["enrichment"] = enrichment

                cpv_codes = enrichment.get("cpv_codes") or []
                cpv_code = cpv_codes[0] if cpv_codes else None

                tender = TenderRaw(
                    external_id=f"TED-{pub_number}",
                    portal_id=self.portal_id,
                    title=str(title)[:500],
                    vergabestelle=vergabestelle or enrichment.get("buyer"),
                    cpv_code=cpv_code,
                    volumen_eur=enrichment.get("contract_value_eur"),
                    url=url,
                    raw_data=raw_data
                )
                tenders.append(tender)
        return tenders

    async def download_documents(self, tender_id: str) -> List[bytes]:
        return []

    def _document_urls(self, value) -> list[str]:
        urls: list[str] = []
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).lower() in {"pdf", "document", "documents", "attachment", "attachments", "download"}:
                    urls.extend(self._document_urls(item))
                elif isinstance(item, str):
                    urls.extend(self._document_urls(item))
                else:
                    urls.extend(self._document_urls(item))
        elif isinstance(value, list):
            for item in value:
                urls.extend(self._document_urls(item))
        elif isinstance(value, str) and value.startswith("http"):
            parsed = urlparse(value)
            path = parsed.path.lower()
            if path.endswith((".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip")) or "/documents/" in path:
                urls.append(value)
        return list(dict.fromkeys(urls))

    async def download_document_assets(self, raw_data: dict) -> list[TenderDocumentAsset]:
        urls = self._document_urls(raw_data)
        assets: list[TenderDocumentAsset] = []
        headers = {"User-Agent": SCRAPER_USER_AGENT}
        async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers=headers) as client:
            allowed_urls = [url for url in urls[:10] if await can_fetch_url_async(url)]
            for index, url in enumerate(allowed_urls):
                if index:
                    await asyncio.sleep(1.0)
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                except httpx.HTTPError:
                    continue
                assets.append(
                    TenderDocumentAsset(
                        content=response.content,
                        filename=safe_document_filename(url, fallback="ted-document.bin"),
                        source_url=url,
                        content_type=response.headers.get("content-type"),
                    )
                )
        return assets
