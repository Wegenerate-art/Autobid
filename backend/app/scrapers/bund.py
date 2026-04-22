import httpx
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List
from app.scrapers.base import BaseScraper, TenderRaw


class BundScraper(BaseScraper):

    portal_id = "bund"
    portal_name = "service.bund.de (Federal Tenders)"
    base_url = "https://www.service.bund.de"
    rss_url = "https://www.service.bund.de/Content/DE/Ausschreibungen/Suche/Formular.html?nn=4641918&view=processForm&input_=4641948&pageLocale=de&templateQueryString=&selectedCategories=&rss=true"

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