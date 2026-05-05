"""Background link health-checker."""

import asyncio
import datetime
import logging

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session
from app.models import Link

logger = logging.getLogger("saf.checker")

CHECK_TIMEOUT = 20  # seconds per request
CONCURRENCY = 5  # max parallel checks


async def check_single_link(client: httpx.AsyncClient, link: Link) -> None:
    """HEAD/GET a single link and update its status fields."""
    try:
        resp = await client.head(link.url, follow_redirects=True, timeout=CHECK_TIMEOUT)
        link.last_status_code = resp.status_code
        link.is_active = resp.status_code < 400
        link.last_check_message = f"HTTP {resp.status_code}"
    except httpx.TimeoutException:
        link.is_active = False
        link.last_status_code = None
        link.last_check_message = "Timeout"
    except Exception as exc:
        link.is_active = False
        link.last_status_code = None
        link.last_check_message = str(exc)[:200]
    link.last_checked = datetime.datetime.utcnow()


async def run_health_check() -> dict[str, int]:
    """Check every stored link and return summary counts."""
    async with async_session() as session:
        result = await session.execute(select(Link))
        links = list(result.scalars().all())

    if not links:
        return {"total": 0, "active": 0, "inactive": 0}

    sem = asyncio.Semaphore(CONCURRENCY)

    async def _bounded(client: httpx.AsyncClient, lnk: Link) -> None:
        async with sem:
            await check_single_link(client, lnk)

    async with httpx.AsyncClient() as client:
        await asyncio.gather(*[_bounded(client, lnk) for lnk in links])

    async with async_session() as session:
        for lnk in links:
            await session.merge(lnk)
        await session.commit()

    active = sum(1 for l in links if l.is_active)
    return {"total": len(links), "active": active, "inactive": len(links) - active}
