from abc import ABC, abstractmethod
from typing import List
from datetime import datetime
from dataclasses import dataclass

@dataclass
class TenderRaw:
    external_id: str
    portal_id: str
    title: str
    vergabestelle: str = None
    cpv_code: str = None
    volumen_eur: float = None
    deadline: datetime = None
    url: str = None
    raw_data: dict = None

class BaseScraper(ABC):
    """Every scraper adapter implements this interface."""
    portal_id: str
    portal_name: str

    @abstractmethod
    async def fetch_new_tenders(self, since: datetime) -> List[TenderRaw]:
        """Returns new tenders since given timestamp."""
        pass

    @abstractmethod
    async def download_documents(self, tender_id: str) -> List[bytes]:
        """Downloads all tender documents (PDFs, etc.)."""
        pass