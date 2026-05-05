"""Saf-Links-Worker — private web app for link management."""

import asyncio
import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_upsert
from sqlalchemy.ext.asyncio import AsyncSession

from app.cleaner import build_download_text, extract_and_clean
from app.database import engine, get_db
from app.link_checker import run_health_check
from app.models import Base, Link
from app.schemas import CleanResult, HealthCheckResult, LinkInfo, PasteInput

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("saf")

scheduler = AsyncIOScheduler()


async def _scheduled_check() -> None:
    try:
        result = await run_health_check()
        logger.info("Scheduled health-check: %s", result)
    except Exception:
        logger.exception("Health-check failed")


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Run health check every 30 minutes
    scheduler.add_job(_scheduled_check, "interval", minutes=30, id="health_check")
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Saf-Links-Worker", version="1.0.0", lifespan=lifespan)

import pathlib

_BASE = pathlib.Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(_BASE / "static")), name="static")
templates = Jinja2Templates(directory=str(_BASE / "templates"))


# ── Pages ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ── API ────────────────────────────────────────────────────────────────

@app.post("/api/clean", response_model=CleanResult)
async def clean_links(body: PasteInput):
    """Extract, de-duplicate, and clean links from raw pasted text."""
    import re
    all_urls = re.findall(r"https?://\S+", body.raw_text)
    unique = extract_and_clean(body.raw_text)
    return CleanResult(
        total_extracted=len(all_urls),
        duplicates_removed=len(all_urls) - len(unique),
        urls=unique,
    )


@app.post("/api/save", response_model=dict)
async def save_links(body: PasteInput, db: AsyncSession = Depends(get_db)):
    """Clean, de-duplicate, and persist links to the database."""
    urls = extract_and_clean(body.raw_text)
    inserted = 0
    skipped = 0
    for url in urls:
        existing = await db.execute(select(Link).where(Link.url == url))
        if existing.scalar_one_or_none() is None:
            db.add(Link(url=url))
            inserted += 1
        else:
            skipped += 1
    await db.commit()
    return {"inserted": inserted, "skipped_duplicates": skipped, "total_in_paste": len(urls)}


@app.get("/api/links", response_model=list[LinkInfo])
async def list_links(db: AsyncSession = Depends(get_db)):
    """Return all saved links with their status."""
    result = await db.execute(select(Link).order_by(Link.created_at.desc()))
    links = result.scalars().all()
    return [
        LinkInfo(
            id=l.id,
            url=l.url,
            is_active=l.is_active,
            last_checked=l.last_checked.isoformat() if l.last_checked else None,
            last_status_code=l.last_status_code,
            last_check_message=l.last_check_message,
            created_at=l.created_at.isoformat(),
        )
        for l in links
    ]


@app.get("/api/stats")
async def stats(db: AsyncSession = Depends(get_db)):
    total = (await db.execute(select(func.count(Link.id)))).scalar() or 0
    active = (
        await db.execute(select(func.count(Link.id)).where(Link.is_active == True))
    ).scalar() or 0
    return {"total": total, "active": active, "inactive": total - active}


@app.post("/api/check-now", response_model=HealthCheckResult)
async def check_now():
    """Trigger an immediate health check on all saved links."""
    result = await run_health_check()
    return HealthCheckResult(**result)


@app.get("/api/download")
async def download_clean(db: AsyncSession = Depends(get_db)):
    """Download all saved links as a clean .txt file."""
    result = await db.execute(select(Link.url).order_by(Link.created_at))
    urls = [row[0] for row in result.all()]
    content = build_download_text(urls, spacing=3)
    return PlainTextResponse(
        content,
        media_type="text/plain",
        headers={"Content-Disposition": "attachment; filename=clean_links.txt"},
    )


@app.delete("/api/links/{link_id}")
async def delete_link(link_id: int, db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Link).where(Link.id == link_id))
    await db.commit()
    return {"deleted": link_id}


@app.delete("/api/links")
async def delete_all_links(db: AsyncSession = Depends(get_db)):
    await db.execute(delete(Link))
    await db.commit()
    return {"status": "all links deleted"}
