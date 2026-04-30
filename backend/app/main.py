from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError
from app.database import engine, Base
from app import models
from app.api import tenders, scraper, customers, ai, bid, digest, submissions, master, adk as adk_api, businesses
from app.config import get_cors_origins, get_settings, validate_runtime_configuration
from app.security import require_user
from app.services.audit import write_audit_log
import os
import time


def init_database():
    settings = get_settings()
    if not settings.auto_create_db_schema:
        return

    retries = int(os.getenv("DB_INIT_RETRIES", "10"))
    delay_seconds = float(os.getenv("DB_INIT_RETRY_DELAY", "2"))

    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError:
            if attempt == retries:
                raise
            time.sleep(delay_seconds)

app = FastAPI(
    title="AutoBid API",
    description="Autonomous AI system for public tenders",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def audit_mutating_requests(request, call_next):
    response = await call_next(request)
    write_audit_log(request, response)
    return response

protected_dependencies = [Depends(require_user)]

app.include_router(tenders.router, dependencies=protected_dependencies)
app.include_router(scraper.router, dependencies=protected_dependencies)
app.include_router(customers.router, dependencies=protected_dependencies)
app.include_router(businesses.router, dependencies=protected_dependencies)
app.include_router(ai.router, dependencies=protected_dependencies)
app.include_router(bid.router, dependencies=protected_dependencies)
app.include_router(digest.router, dependencies=protected_dependencies)
app.include_router(submissions.router, dependencies=protected_dependencies)
app.include_router(master.router, dependencies=protected_dependencies)
app.include_router(adk_api.router, dependencies=protected_dependencies)

@app.on_event("startup")
def on_startup():
    validate_runtime_configuration()
    init_database()

@app.get("/")
async def root():
    return {"status": "ok", "message": "AutoBid API is running"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
