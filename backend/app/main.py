from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app import models
from app.api import tenders, scraper, customers, ai, bid

models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AutoBid API",
    description="Autonomous AI system for public tenders",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tenders.router)
app.include_router(scraper.router)
app.include_router(customers.router)
app.include_router(ai.router)
app.include_router(bid.router)

@app.get("/")
async def root():
    return {"status": "ok", "message": "AutoBid API is running"}

@app.get("/health")
async def health():
    return {"status": "healthy"}