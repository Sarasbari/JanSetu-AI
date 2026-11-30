import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import limiter
from app.api.routes_admin import router as admin_router
from app.api.routes_citizen import router as citizen_router
from app.api.routes_officer import router as officer_router
from app.config import settings
from app.db import Base, SessionLocal, engine
from app.db.session import ensure_schema_columns
from app.services.csv_loader import HISTORY_RECORDS, ingest_all_csvs
from app.services.rag_store import get_rag_store

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("jansetu")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create DB tables, ingest CSVs, and ensure ChromaDB index is populated on boot."""
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)
    db = SessionLocal()
    try:
        counts = ingest_all_csvs(db)
        logger.info("Startup CSV ingestion complete: %s", counts)
    finally:
        db.close()

    rag = get_rag_store()
    rag.index_history_if_empty(HISTORY_RECORDS)
    yield


app = FastAPI(
    title="JanSetu AI API",
    version="0.1.0",
    description="Autonomous, policy-gated multi-agent grievance redressal API",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response

app.include_router(citizen_router, prefix="/api/v1")
app.include_router(officer_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")


@app.api_route("/", methods=["GET", "HEAD"])
async def root_status() -> dict[str, str]:
    """Service metadata endpoint for Render root probes and direct browser visits."""
    return {
        "service": "jansetu-ai-backend",
        "status": "ok",
        "version": "0.1.0",
        "health": "/health",
        "docs": "/docs",
        "api_prefix": "/api/v1",
    }


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness check for Render and local verification."""
    return {"status": "ok", "service": "jansetu-ai-backend"}
