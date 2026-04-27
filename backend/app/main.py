from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError
from app.database import engine, Base
from app import models
from app.api import tenders, scraper, customers, ai, bid, digest, submissions, master
import os
import time

def get_cors_origins():
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


def init_database():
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

app.include_router(tenders.router)
app.include_router(scraper.router)
app.include_router(customers.router)
app.include_router(ai.router)
app.include_router(bid.router)
app.include_router(digest.router)
app.include_router(submissions.router)
app.include_router(master.router)

@app.on_event("startup")
def on_startup():
    init_database()

@app.get("/")
async def root():
    return {"status": "ok", "message": "AutoBid API is running"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
