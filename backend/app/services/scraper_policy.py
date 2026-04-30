import asyncio
from functools import lru_cache
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser


SCRAPER_USER_AGENT = "AutoBid/1.0 (tender document fetcher)"


@lru_cache(maxsize=32)
def _robots_for_origin(origin: str) -> RobotFileParser | None:
    parser = RobotFileParser()
    parser.set_url(f"{origin}/robots.txt")
    try:
        parser.read()
    except Exception:
        return None
    return parser


def can_fetch_url(url: str, user_agent: str = SCRAPER_USER_AGENT) -> bool:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return False
    parser = _robots_for_origin(f"{parsed.scheme}://{parsed.netloc}")
    if not parser:
        return True
    return parser.can_fetch(user_agent, url)


async def can_fetch_url_async(url: str, user_agent: str = SCRAPER_USER_AGENT) -> bool:
    return await asyncio.to_thread(can_fetch_url, url, user_agent)
