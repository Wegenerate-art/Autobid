from fastapi import FastAPI
from app.database import engine, Base
from app import models
from app.api import tenders

models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="AutoBid API",
    description="Autonomous AI system for public tenders",
    version="0.1.0"
)

app.include_router(tenders.router)

@app.get("/")
async def root():
    return {"status": "ok", "message": "AutoBid API is running"}

@app.get("/health")
async def health():
    return {"status": "healthy"}