"""Lightweight Telegram long-polling bot for UMKM staple food queries."""

import logging
import time
from typing import Any

import httpx

from pantausembako.bot.notifier import (
    TELEGRAM_API_BASE,
    format_alerts_message,
    format_compare_provinces_message,
    format_commodity_check_message,
    format_daily_prices_message,
    format_price_change_message,
    format_provinces_message,
    format_province_price_ranking,
    format_savings_message,
    get_telegram_config,
    send_telegram_message,
)
from pantausembako.ingestion.config import DEFAULT_PROVINCE_CODE
from pantausembako.nlp.entities import COMMODITY_NAMES
from pantausembako.nlp.intents import Intent
from pantausembako.nlp.parser import parse
from pantausembako.web.queries import (
    fetch_active_provinces,
    fetch_commodity_prices_across_provinces,
    fetch_dashboard_summary,
    fetch_latest_alerts,
    fetch_price_change,
    resolve_province,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pantausembako.bot.polling")

HELP_TEXT = "\n".join(
    [
        "Halo! Ini bot PantauSembako (6 provinsi aktif).",
        "Perintah yang bisa dipakai:",
        "",
        "/provinsi - Daftar provinsi yang aktif dipantau",
        "/harga [provinsi] - Harga 5 bahan dapur hari ini (default: Sulsel)",
        "/hemat [provinsi] - Urutan bahan paling hemat kalau beli grosir",
        "/peringatan [provinsi] - Lonjakan harga semua provinsi atau 1 daerah",
        "/cek <bahan> [provinsi] - Rincian fluktuasi 1 bahan (misal: /cek cabai jatim)",
    ]
)


def _unknown_province_message(query: str) -> str:
    return (
        f"Provinsi '{query}' tidak ditemukan. "
        "Ketik /provinsi untuk melihat daftar provinsi dan singkatan yang tersedia."
    )


def _parse_cek_argument(arg: str) -> tuple[str, dict[str, Any]]:
    """Split '/cek <commodity> [province]' into commodity term and resolved province."""
    tokens = arg.split()
    for suffix_len in (2, 1):
        if len(tokens) > suffix_len:
            candidate = " ".join(tokens[-suffix_len:])
            resolved = resolve_province(candidate)
            if resolved is not None:
                return " ".join(tokens[:-suffix_len]), resolved

    default_prov = resolve_province(None) or {
        "code": DEFAULT_PROVINCE_CODE,
        "slug": "sulsel",
        "name": "Sulawesi Selatan",
    }
    return arg, default_prov


def handle_command(text: str) -> str:
    """Route a Telegram user message to the corresponding response text."""
    cleaned = text.strip()
    if not cleaned:
        return HELP_TEXT

    if cleaned.startswith("/"):
        return _handle_slash_command(cleaned)

    return _handle_nlp(cleaned)


def _handle_slash_command(text: str) -> str:
    """Route traditional slash commands."""
    parts = text.split(maxsplit=1)
    cmd = parts[0].split("@")[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/start", "/help", "/bantuan"):
        return HELP_TEXT

    if cmd in ("/provinsi", "/daerah"):
        return format_provinces_message(fetch_active_provinces())

    if cmd == "/harga":
        province = resolve_province(arg or None)
        if province is None:
            return _unknown_province_message(arg)
        return format_daily_prices_message(
            fetch_dashboard_summary(province_code=province["code"])
        )

    if cmd == "/hemat":
        province = resolve_province(arg or None)
        if province is None:
            return _unknown_province_message(arg)
        return format_savings_message(
            fetch_dashboard_summary(province_code=province["code"])
        )

    if cmd == "/peringatan":
        if not arg or arg.lower() in ("semua", "all"):
            return format_alerts_message(fetch_latest_alerts())
        province = resolve_province(arg)
        if province is None:
            return _unknown_province_message(arg)
        return format_alerts_message(
            fetch_latest_alerts(province_code=province["code"]),
            province_name=province["name"],
        )

    if cmd == "/cek":
        if not arg:
            return (
                "Tuliskan nama bahannya setelah /cek, misalnya: "
                "/cek cabai atau /cek cabai jatim."
            )
        commodity_query, province = _parse_cek_argument(arg)
        return format_commodity_check_message(
            commodity_query,
            province_code=province["code"],
        )

    return (
        "Perintah belum dikenali. Ketik /provinsi, /harga [provinsi], "
        "/hemat [provinsi], /peringatan [provinsi], atau /cek cabai [provinsi]. "
        "Atau ketik bahasa biasa, misalnya: harga cabai di sulsel."
    )


def _handle_nlp(text: str) -> str:
    """Route natural language messages through the NLP parser."""
    result = parse(text)

    if result.message:
        return result.message

    province_code = result.province_code or DEFAULT_PROVINCE_CODE
    commodity_name = (
        COMMODITY_NAMES.get(result.commodity_slug) if result.commodity_slug else None
    )

    if result.intent == Intent.PRICE_CHECK:
        if result.commodity_slug:
            return format_commodity_check_message(
                result.commodity_slug,
                province_code=province_code,
            )
        return format_daily_prices_message(
            fetch_dashboard_summary(province_code=province_code)
        )

    if result.intent == Intent.SAVINGS:
        return format_savings_message(
            fetch_dashboard_summary(province_code=province_code)
        )

    if result.intent == Intent.ALERTS:
        return format_alerts_message(
            fetch_latest_alerts(province_code=result.province_code)
        )

    if result.intent == Intent.PRICE_CHANGE:
        if result.commodity_slug:
            return format_price_change_message(
                fetch_price_change(
                    commodity_slug=result.commodity_slug,
                    province_code=result.province_code,
                ),
                commodity_name=commodity_name,
                province_name=resolve_province(province_code)["name"]
                if result.province_code
                else None,
            )
        return format_alerts_message(
            fetch_latest_alerts(province_code=result.province_code)
        )

    if result.intent == Intent.CHEAPEST_PROVINCE:
        if not result.commodity_slug:
            return "Bahan apa yang mau dicek? Contoh: di mana cabai paling murah?"
        return format_province_price_ranking(
            commodity_name,
            fetch_commodity_prices_across_provinces(result.commodity_slug),
            cheapest=True,
        )

    if result.intent == Intent.MOST_EXPENSIVE_PROVINCE:
        if not result.commodity_slug:
            return "Bahan apa yang mau dicek? Contoh: di mana beras paling mahal?"
        return format_province_price_ranking(
            commodity_name,
            fetch_commodity_prices_across_provinces(result.commodity_slug),
            cheapest=False,
        )

    if result.intent == Intent.COMPARE_PROVINCES:
        if not result.province_code or not result.province_code2:
            return (
                "Bandingkan dua daerah, contoh: "
                "bandingkan cabai sulsel vs jakarta."
            )
        return format_compare_provinces_message(
            fetch_dashboard_summary(province_code=result.province_code),
            fetch_dashboard_summary(province_code=result.province_code2),
            commodity_slug=result.commodity_slug,
        )

    if result.intent == Intent.LIST_PROVINCES:
        return format_provinces_message(fetch_active_provinces())

    return HELP_TEXT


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
