"""Telegram message formatters and HTTP sender using httpx (no extra bot library)."""

import logging
import os
from typing import Any

from dotenv import load_dotenv
import httpx

from pantausembako.ingestion.config import ROOT_DIR
from pantausembako.web.queries import fetch_commodity_detail, fetch_dashboard_summary

logger = logging.getLogger("pantausembako.bot")

TELEGRAM_API_BASE = "https://api.telegram.org"

STATUS_LABELS = {
    "spike": "Naik tajam",
    "watch": "Agak naik",
    "stable": "Stabil",
    "down": "Turun",
}


def get_telegram_config() -> tuple[str | None, str | None]:
    """Load TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID from .env."""
    load_dotenv(ROOT_DIR / ".env")
    token = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip() or None
    chat_id = (os.getenv("TELEGRAM_CHAT_ID") or "").strip() or None
    return token, chat_id


def _rp(value: int | float | None) -> str:
    if value is None:
        return "belum ada data"
    return "Rp" + f"{round(value):,}".replace(",", ".")


def _pct(value: float | None) -> str:
    if value is None:
        return "0%"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.1f}%".replace(".", ",")


def format_daily_prices_message(summary: dict[str, Any]) -> str:
    """Format everyday Indonesian summary of all 5 staple food prices."""
    updated = summary.get("updated_at") or "-"
    lines = [
        f"Harga Bahan Dapur Sulsel ({updated})",
        "Pasar Tradisional vs Pedagang Besar (Grosir)",
        "",
    ]

    for item in summary.get("commodities", []):
        status = STATUS_LABELS.get(item["status"], "Stabil")
        unit = item["unit"]
        retail = _rp(item["retail_price_idr"])
        wholesale = _rp(item["wholesale_price_idr"])
        pct = _pct(item["pct_vs_ma7"])
        lines.append(f"- {item['name']} ({status}, {pct} dari minggu lalu)")
        lines.append(f"  Pasar: {retail}/{unit} | Grosir: {wholesale}/{unit}")

    lines.append("")
    lines.append("Ketik /hemat untuk lihat selisih grosir terbesar, atau /cek cabai untuk rincian.")
    return "\n".join(lines)


def format_savings_message(summary: dict[str, Any]) -> str:
    """Format wholesale savings ranking for MSMEs."""
    updated = summary.get("updated_at") or "-"
    items = [
        c
        for c in summary.get("commodities", [])
        if c.get("savings_idr") and c["savings_idr"] > 0
    ]
    items.sort(key=lambda c: c.get("savings_pct") or 0.0, reverse=True)

    lines = [
        f"Peluang Hemat Kulakan Sulsel ({updated})",
        "Urutan hemat terbesar jika belanja ke Pedagang Besar:",
        "",
    ]

    if not items:
        lines.append("Saat ini harga grosir dan pasar tradisional hampir sama.")
        return "\n".join(lines)

    for idx, item in enumerate(items, start=1):
        unit = item["unit"]
        pct_str = f"{item['savings_pct']:.1f}%".replace(".", ",")
        lines.append(
            f"{idx}. {item['name']}: hemat {_rp(item['savings_idr'])}/{unit} ({pct_str})"
        )
        lines.append(
            f"   Grosir {_rp(item['wholesale_price_idr'])} vs Pasar {_rp(item['retail_price_idr'])}"
        )

    return "\n".join(lines)


def format_alerts_message(alerts: list[dict[str, Any]]) -> str:
    """Format active price spike / 30-day high alerts."""
    if not alerts:
        return "Kabar baik: belum ada lonjakan harga bahan pokok yang perlu diwaspadai hari ini."

    lines = [
        "Peringatan Harga Bahan Dapur Sulsel",
        "Bahan berikut sedang naik cukup tinggi dibanding minggu lalu:",
        "",
    ]
    for alert in alerts:
        lines.append(f"- {alert['message']}")

    lines.append("")
    lines.append("Tips: cek harga Pedagang Besar (/hemat) sebelum belanja stok.")
    return "\n".join(lines)


def format_commodity_check_message(query: str) -> str:
    """Find a commodity by partial name/slug and format its fluctuation summary."""
    term = query.strip().lower()
    summary = fetch_dashboard_summary()
    match = next(
        (
            c
            for c in summary["commodities"]
            if term in c["name"].lower() or term in c["slug"].lower()
        ),
        None,
    )
    if match is None:
        available = ", ".join(c["name"] for c in summary["commodities"])
        return f"Bahan '{query}' belum ditemukan. Bahan yang tersedia: {available}."

    detail = fetch_commodity_detail(match["slug"], days=30)
    if detail is None:
        return f"Rincian harga untuk {match['name']} belum tersedia."

    c = detail["commodity"]
    stats = detail["period_stats"]
    unit = c["unit"]
    status = STATUS_LABELS.get(c["status"], "Stabil")

    lines = [
        f"{c['name']} ({status})",
        f"Data terakhir: {detail['updated_at']}",
        "",
        f"Pasar Tradisional: {_rp(c['retail_price_idr'])}/{unit} ({_pct(c['pct_vs_ma7'])} dari minggu lalu)",
        f"Pedagang Besar: {_rp(c['wholesale_price_idr'])}/{unit}",
        f"Acuan Kemendag: {_rp(c['sp2kp_price_idr'])}/{unit}",
    ]

    if c.get("savings_idr") and c["savings_idr"] > 0:
        pct_str = f"{c['savings_pct']:.1f}%".replace(".", ",")
        lines.append(f"Hemat grosir: {_rp(c['savings_idr'])}/{unit} ({pct_str})")

    lines.append("")
    lines.append(
        f"Fluktuasi {stats['days']} hari terakhir: "
        f"termurah {_rp(stats['min_retail_idr'])}, "
        f"rata-rata {_rp(stats['avg_retail_idr'])}, "
        f"tertinggi {_rp(stats['max_retail_idr'])}."
    )
    return "\n".join(lines)


def send_telegram_message(
    text: str,
    chat_id: str | None = None,
    token: str | None = None,
    dry_run: bool = False,
) -> bool:
    """Send a plain text message via Telegram Bot API. Returns True if sent."""
    env_token, env_chat_id = get_telegram_config()
    bot_token = token or env_token
    target_chat = chat_id or env_chat_id

    if dry_run or not bot_token or not target_chat:
        logger.info("Telegram send skipped (dry_run=%s, configured=%s)", dry_run, bool(bot_token and target_chat))
        return False

    url = f"{TELEGRAM_API_BASE}/bot{bot_token}/sendMessage"
    response = httpx.post(
        url,
        json={"chat_id": target_chat, "text": text},
        timeout=15.0,
    )
    response.raise_for_status()
    return True


def notify_alerts(alerts: list[dict[str, Any]], dry_run: bool = False) -> bool:
    """Send newly triggered alerts to the configured Telegram chat."""
    if not alerts:
        return False
    message = format_alerts_message(alerts)
    return send_telegram_message(message, dry_run=dry_run)


if __name__ == "__main__":
    summary = fetch_dashboard_summary()
    print("=== PREVIEW /harga ===")
    print(format_daily_prices_message(summary))
    print("\n=== PREVIEW /hemat ===")
    print(format_savings_message(summary))
    print("\n=== PREVIEW /peringatan ===")
    print(format_alerts_message(summary["alerts"]))
