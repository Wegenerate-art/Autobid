import httpx
import xml.etree.ElementTree as ET
import re
import asyncio
from datetime import datetime
from typing import List
from urllib.parse import urljoin
from app.scrapers.base import BaseScraper, TenderRaw
from app.services.scraper_policy import SCRAPER_USER_AGENT, can_fetch_url_async
from app.services.tender_documents import TenderDocumentAsset, safe_document_filename


class BundScraper(BaseScraper):

    portal_id = "bund"
    portal_name = "service.bund.de (Federal Tenders)"
    base_url = "https://www.service.bund.de"
    rss_url = "https://www.service.bund.de/Content/Globals/Functions/RSSFeed/RSSGenerator_Ausschreibungen.xml"

    async def fetch_new_tenders(self, since: datetime) -> List[TenderRaw]:
        headers = {"User-Agent": "AutoBid/1.0 (tender aggregator)"}

        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            response = await client.get(self.rss_url, headers=headers)
            response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if "html" in content_type or response.text.strip().startswith("<!"):
            print(f"[BundScraper] Warning: received HTML instead of RSS. Status: {response.status_code}")
            print(f"[BundScraper] Content-Type: {content_type}")
            print(f"[BundScraper] Response preview: {response.text[:300]}")
            return []

        try:
            root = ET.fromstring(response.text)
        except ET.ParseError as e:
            print(f"[BundScraper] XML parse error: {e}")
            print(f"[BundScraper] Response preview: {response.text[:300]}")
            return []

        channel = root.find("channel")
        items = channel.findall("item") if channel else []

        tenders = []
        for item in items:
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            guid = item.findtext("guid", link).strip()
            pub_date_str = item.findtext("pubDate", "").strip()
            description = item.findtext("description", "").strip()

            if pub_date_str:
                try:
                    pub_date = datetime.strptime(pub_date_str, "%a, %d %b %Y %H:%M:%S %z")
                    if pub_date.replace(tzinfo=None) < since:
                        continue
                except ValueError:
                    pass

            external_id = f"BUND-{guid.split('/')[-1] if '/' in guid else guid}"

            tender = TenderRaw(
                external_id=external_id,
                portal_id=self.portal_id,
                title=title,
                url=link,
                raw_data={
                    "guid": guid,
                    "title": title,
                    "link": link,
                    "pubDate": pub_date_str,
                    "description": description,
                }
            )
            tenders.append(tender)

        return tenders

    async def download_documents(self, tender_id: str) -> List[bytes]:
        return []

    def _attachment_urls(self, detail_url: str, html: str) -> list[str]:
        urls: list[str] = []
        for href in re.findall(r'href=["\']([^"\']+)["\']', html, flags=re.IGNORECASE):
            candidate = urljoin(detail_url, href)
            path = candidate.split("?", 1)[0].lower()
            if path.endswith((".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip")) or "download" in path:
                urls.append(candidate)
        return list(dict.fromkeys(urls))

    async def download_document_assets(self, raw_data: dict) -> list[TenderDocumentAsset]:
        detail_url = raw_data.get("link") if isinstance(raw_data, dict) else None
        if not detail_url:
            return []

        if not await can_fetch_url_async(detail_url):
            return []

        headers = {"User-Agent": SCRAPER_USER_AGENT}
        assets: list[TenderDocumentAsset] = []
        async with httpx.AsyncClient(timeout=45, follow_redirects=True, headers=headers) as client:
            try:
                detail_response = await client.get(detail_url)
                detail_response.raise_for_status()
            except httpx.HTTPError:
                return []

            urls = self._attachment_urls(detail_url, detail_response.text)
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
                        filename=safe_document_filename(url, fallback="bund-document.bin"),
                        source_url=url,
                        content_type=response.headers.get("content-type"),
                    )
                )
        return assets
