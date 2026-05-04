import httpx
from datetime import datetime
from typing import List
from urllib.parse import urlparse
from app.scrapers.base import BaseScraper, TenderRaw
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
                "organisation-name-buyer"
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
        for notice in data.get("notices", []):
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

            tender = TenderRaw(
                external_id=f"TED-{pub_number}",
                portal_id=self.portal_id,
                title=str(title)[:500],
                vergabestelle=vergabestelle,
                url=url,
                raw_data=notice
            )
            tenders.append(tender)
        return tenders

    async def download_documents(self, tender_id: str) -> List[bytes]:
        if not tender_id.startswith("http"):
            return []
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(tender_id)
            response.raise_for_status()
            return [response.content]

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
        headers = {"User-Agent": "AutoBid/1.0 (tender document fetcher)"}
        async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers=headers) as client:
            for url in urls[:10]:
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
