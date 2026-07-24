"""
main.py

FastAPI application setup and startup lifecycle. Seeds the in-memory
database on startup so the PoC is immediately usable.

Run locally with:
    uvicorn main:app --reload
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from database import init_db
from routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables and seed baseline PoC data.
    init_db()
    yield
    # (No shutdown work needed for an in-memory PoC database.)


app = FastAPI(
    title="TradeStream API",
    description=(
        "Proof of Concept API for tracking retail portfolio performance "
        "across individual tickers and custom sector groupings, with "
        "cache-first / external-fallback market data sourcing and "
        "audit-oriented data provenance tagging."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)


@app.get("/health", tags=["meta"], summary="Basic liveness check")
def health_check() -> dict:
    return {"status": "ok"}
