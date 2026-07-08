"""Nisab — Zakat calculator. API under /api, static UI at the root."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router

app = FastAPI(
    title="Nisab",
    description="Zakat calculator with live nisab thresholds and full-math breakdowns.",
    version="0.1.0",
)
app.include_router(router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "nisab"}


if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
