"""FastAPI web server for the PantauSembako UMKM dashboard."""

import hmac
import logging
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pantausembako.bot.notifier import get_telegram_config, send_telegram_message
from pantausembako.bot.polling import handle_command
from pantausembako.ingestion.config import DEFAULT_PROVINCE_CODE, ROOT_DIR
from pantausembako.web.queries import (
    fetch_active_provinces,
    fetch_commodity_detail,
    fetch_dashboard_summary,
    resolve_province,
)

logger = logging.getLogger("pantausembako.web")

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="PantauSembako",
    description="Daily staple food price monitor for culinary MSMEs across major Indonesian provinces.",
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


@app.get("/api/provinces")
def get_provinces(response: Response) -> dict[str, Any]:
    """Return all active provinces supported by the dashboard."""
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return {
        "default_code": DEFAULT_PROVINCE_CODE,
        "provinces": fetch_active_provinces(),
    }


@app.get("/api/dashboard")
def get_dashboard(
    response: Response,
    days: int = Query(default=14, ge=7, le=60),
    province: str | None = Query(default=None),
) -> dict[str, Any]:
    """Return latest commodity cards, sparklines, active alerts, and Telegram bot link."""
    resolved = resolve_province(province)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Province not found.")
    response.headers["Cache-Control"] = "no-store, max-age=0"
    data = fetch_dashboard_summary(
        sparkline_days=days,
        province_code=resolved["code"],
    )
    data["bot"] = get_bot_info()
    return data


@app.get("/api/commodities/{slug}")
def get_commodity_detail(
    slug: str,
    response: Response,
    days: int = Query(default=30, ge=7, le=90),
    province: str | None = Query(default=None),
) -> dict[str, Any]:
    """Return daily price history and fluctuation details for one commodity."""
    resolved = resolve_province(province)
    if resolved is None:
        raise HTTPException(status_code=404, detail="Province not found.")
    detail = fetch_commodity_detail(
        slug=slug,
        days=days,
        province_code=resolved["code"],
    )
    if detail is None:
        raise HTTPException(status_code=404, detail="Commodity not found.")
    response.headers["Cache-Control"] = "no-store, max-age=0"
    return detail


@app.post("/api/telegram/webhook")
def telegram_webhook(
    payload: dict[str, Any],
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> dict[str, bool]:
    """Handle incoming Telegram Bot webhook updates on serverless deployments."""
    load_dotenv(ROOT_DIR / ".env")
    expected_secret = (os.getenv("TELEGRAM_WEBHOOK_SECRET") or "").strip()
    if expected_secret:
        received = (x_telegram_bot_api_secret_token or "").strip()
        if not hmac.compare_digest(received, expected_secret):
            raise HTTPException(status_code=403, detail="Invalid webhook secret.")

    message = payload.get("message") or {}
    text = message.get("text")
    chat_id = str((message.get("chat") or {}).get("id") or "")
    if not text or not chat_id:
        return {"ok": True}

    token, _ = get_telegram_config()
    if not token:
        logger.warning("Telegram webhook received a message, but TELEGRAM_BOT_TOKEN is missing.")
        return {"ok": True}

    try:
        reply = handle_command(text)
        send_telegram_message(reply, chat_id=chat_id, token=token)
    except Exception:
        logger.exception("Failed to process Telegram webhook message for chat_id=%s", chat_id)

    return {"ok": True}


def run() -> None:
    """Run the local development server."""
    import uvicorn

    uvicorn.run("pantausembako.web.app:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    run()
