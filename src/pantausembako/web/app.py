"""FastAPI web server for the PantauSembako UMKM dashboard."""

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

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


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the main UMKM dashboard page."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/dashboard")
def get_dashboard(
    response: Response,
    days: int = Query(default=14, ge=7, le=60),
) -> dict[str, Any]:
    """Return latest commodity cards, sparklines, and active alerts."""
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return fetch_dashboard_summary(sparkline_days=days)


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
