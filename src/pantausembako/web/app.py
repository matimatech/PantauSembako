"""FastAPI web server for the PantauSembako UMKM dashboard."""

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pantausembako.ingestion.config import ROOT_DIR
from pantausembako.web.queries import (
    fetch_commodity_detail,
    fetch_dashboard_summary,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="PantauSembako Sulsel",
    description="Daily staple food price monitor for culinary MSMEs in South Sulawesi.",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_bot_info() -> dict[str, str | None]:
    """Return public Telegram bot link info if TELEGRAM_BOT_USERNAME is configured."""
    load_dotenv(ROOT_DIR / ".env")
    raw = (os.getenv("TELEGRAM_BOT_USERNAME") or "").strip().lstrip("@")
    if not raw:
        return {"username": None, "url": None}
    return {"username": raw, "url": f"https://t.me/{raw}?start=web"}


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the main UMKM dashboard page."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/dashboard")
def get_dashboard(
    response: Response,
    days: int = Query(default=14, ge=7, le=60),
) -> dict[str, Any]:
    """Return latest commodity cards, sparklines, active alerts, and Telegram bot link."""
    response.headers["Cache-Control"] = "no-store, max-age=0"
    data = fetch_dashboard_summary(sparkline_days=days)
    data["bot"] = get_bot_info()
    return data


@app.get("/api/commodities/{slug}")
def get_commodity_detail(
    slug: str,
    response: Response,
    days: int = Query(default=30, ge=7, le=90),
) -> dict[str, Any]:
    """Return daily price history and fluctuation details for one commodity."""
    detail = fetch_commodity_detail(slug=slug, days=days)
    if detail is None:
        raise HTTPException(status_code=404, detail="Commodity not found.")
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return detail


def run() -> None:
    """Run the local development server."""
    import uvicorn

    uvicorn.run("pantausembako.web.app:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    run()
