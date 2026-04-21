import httpx
from datetime import datetime
from typing import List
from app.scrapers.base import BaseScraper, TenderRaw

class TEDScraper(BaseScraper):
    portal_id = "ted"
    portal_name = "TED - Tenders Electronic Daily (EU)"
    base_url = "https://api.ted.europa.eu/v3"

    async def fetch_new_tenders(self, since: datetime) -> List[TenderRaw]:
        since_str = since.strftime("%Y%m%d")
        payload = {
            "query": f"PD>={since_str}",
            "fields": ["identifier-part", "description-glo"],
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
            url = html_links.get("ENG", html_links.get(next(iter(html_links), ""), ""))

            tender = TenderRaw(
                external_id=f"TED-{pub_number}",
                portal_id=self.portal_id,
                title=f"TED Notice {pub_number}",
                url=url,
                raw_data=notice
            )
            tenders.append(tender)
        return tenders

    async def download_documents(self, tender_id: str) -> List[bytes]:
        return []