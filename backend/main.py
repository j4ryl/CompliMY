"""
CompliMY — FastAPI Application Entry Point
Built for NexHack 2026
"""
import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

# Load .env from the CompliMY project root.
load_dotenv(
    dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"),
    override=False,
)

from backend.db import get_db, init_db
from backend.data import seed_documents, seed_obligations, seed_demo, seed_kyc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


# ── Scheduled Jobs ─────────────────────────────────────────────────────────

def _start_scheduler():
    from apscheduler.schedulers.background import BackgroundScheduler
    from backend.services.scraper import scrape_all
    from backend.services.lifecycle import run_full_lifecycle

    def scheduled_scrape():
        logger.info("APScheduler: running scheduled scrape...")
        try:
            result = scrape_all()
            logger.info("Scheduled scrape complete: %s new regulations.", result.get("total_new", 0))
            # Run lifecycle for each new regulation
            for source_data in result.get("by_source", {}).values():
                for reg_id in source_data.get("ids", []):
                    try:
                        run_full_lifecycle(reg_id)
                    except Exception as exc:
                        logger.warning("Lifecycle error for %s: %s", reg_id, exc)
        except Exception as exc:
            logger.error("Scheduled scrape failed: %s", exc)

    scheduler = BackgroundScheduler()
    scheduler.add_job(scheduled_scrape, "interval", hours=6, id="scrape_job")
    scheduler.start()
    logger.info("APScheduler started — scraping every 6 hours.")
    return scheduler


# ── Lifespan ───────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Initialising database...")
    init_db()

    logger.info("Running seed scripts...")
    conn = get_db()
    try:
        seed_documents.run(conn)
        seed_obligations.run(conn)
        seed_demo.run(conn)
        seed_kyc.run(conn)
    finally:
        conn.close()

    scheduler = _start_scheduler()

    yield

    # Shutdown
    scheduler.shutdown(wait=False)
    logger.info("Scheduler shut down.")


# ── App ────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="CompliMY",
    description="Compliance management backend for Malaysian fund management companies.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — open
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── API Key Auth ───────────────────────────────────────────────────────────

def require_api_key(request: Request):
    """
    Verify X-API-Key header against SECRET_KEY env var.
    Skip auth if SECRET_KEY is not set, or for OPTIONS requests.
    """
    if request.method == "OPTIONS":
        return

    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        # Auth not configured — allow all
        return

    api_key = request.headers.get("X-API-Key")
    if not api_key or api_key != secret_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


# ── Routes ─────────────────────────────────────────────────────────────────

from backend.routes import regulations, documents, obligations, kyc, slack, audit, reports, diffs
from mimi.webhooks import router as mimi_router

API_PREFIX = "/api"

app.include_router(
    regulations.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    diffs.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    documents.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    obligations.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    kyc.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    slack.router,
    prefix=API_PREFIX,
    # No API key — Slack authenticates via signing secret
)
app.include_router(
    audit.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    reports.router,
    prefix=API_PREFIX,
    dependencies=[Depends(require_api_key)],
)
app.include_router(
    mimi_router,
    prefix=f"{API_PREFIX}/mimi",
    # No API key for cross-team webhooks
)


# ── Health Check ───────────────────────────────────────────────────────────

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "CompliMY"}


@app.get("/")
def root():
    return {
        "service": "CompliMY",
        "version": "1.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
