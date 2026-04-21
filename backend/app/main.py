from fastapi import FastAPI

app = FastAPI(
    title="AutoBid API",
    description="Autonomous AI system for public tenders",
    version="0.1.0"
)

@app.get("/")
async def root():
    return {"status": "ok", "message": "AutoBid API is running"}

@app.get("/health")
async def health():
    return {"status": "healthy"}