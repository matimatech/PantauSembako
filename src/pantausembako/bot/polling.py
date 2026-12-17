"""Lightweight Telegram long-polling bot for UMKM staple food queries."""

import logging
import time

import httpx

from pantausembako.bot.notifier import (
    TELEGRAM_API_BASE,
    format_alerts_message,
    format_commodity_check_message,
    format_daily_prices_message,
    format_savings_message,
    get_telegram_config,
    send_telegram_message,
)
from pantausembako.web.queries import fetch_dashboard_summary

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pantausembako.bot.polling")

HELP_TEXT = "\n".join(
    [
        "Halo! Ini bot PantauSembako Sulawesi Selatan.",
        "Perintah yang bisa dipakai:",
        "",
        "/harga - Lihat harga 5 bahan dapur hari ini",
        "/hemat - Urutan bahan paling hemat kalau beli grosir",
        "/peringatan - Bahan yang sedang naik tajam",
        "/cek cabai - Rincian fluktuasi 1 bahan (bisa ganti bawang, telur, beras, minyak)",
    ]
)


def handle_command(text: str) -> str:
    """Route a Telegram user message to the corresponding response text."""
    cleaned = text.strip()
    if not cleaned:
        return HELP_TEXT

    parts = cleaned.split(maxsplit=1)
    cmd = parts[0].split("@")[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/start", "/help", "/bantuan"):
        return HELP_TEXT

    if cmd == "/harga":
        return format_daily_prices_message(fetch_dashboard_summary())

    if cmd == "/hemat":
        return format_savings_message(fetch_dashboard_summary())

    if cmd == "/peringatan":
        return format_alerts_message(fetch_dashboard_summary()["alerts"])

    if cmd == "/cek":
        if not arg:
            return "Tuliskan nama bahannya setelah /cek, misalnya: /cek cabai atau /cek telur."
        return format_commodity_check_message(arg)

    return "Perintah belum dikenali. Ketik /harga, /hemat, /peringatan, atau /cek cabai."


def run_polling() -> None:
    """Poll Telegram getUpdates continuously and reply to incoming commands."""
    token, _ = get_telegram_config()
    if not token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is not set in .env. Create a bot via @BotFather first."
        )

    url = f"{TELEGRAM_API_BASE}/bot{token}/getUpdates"
    offset = 0
    logger.info("PantauSembako Telegram bot started (long polling)...")

    while True:
        try:
            resp = httpx.get(
                url,
                params={"timeout": 25, "offset": offset},
                timeout=35.0,
            )
            resp.raise_for_status()
            updates = resp.json().get("result", [])

            for update in updates:
                offset = update["update_id"] + 1
                message = update.get("message") or {}
                text = message.get("text")
                chat_id = str((message.get("chat") or {}).get("id") or "")
                if not text or not chat_id:
                    continue

                logger.info("Command from chat_id=%s: %s", chat_id, text)
                reply = handle_command(text)
                send_telegram_message(reply, chat_id=chat_id, token=token)
        except KeyboardInterrupt:
            logger.info("Bot stopped by user.")
            break
        except Exception:
            logger.exception("Polling error; retrying in 5 seconds...")
            time.sleep(5)


if __name__ == "__main__":
    run_polling()
