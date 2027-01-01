"""Telegram message formatters and HTTP sender using httpx (no extra bot library)."""

import logging
import os
from typing import Any

from dotenv import load_dotenv
import httpx

from pantausembako.ingestion.config import DEFAULT_PROVINCE_CODE, ROOT_DIR
from pantausembako.web.queries import (
    PROVINCE_ALIASES,
    fetch_active_provinces,
    fetch_commodity_detail,
    fetch_dashboard_summary,
    fetch_latest_alerts,
)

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


def _province_name(summary: dict[str, Any]) -> str:
    province = summary.get("province") or {}
    return str(province.get("name") or "Sulawesi Selatan")


def _short_alias(code: str, slug: str) -> str:
    for alias, mapped_code in PROVINCE_ALIASES.items():
        if mapped_code == code:
            return alias
    return slug


def format_provinces_message(provinces: list[dict[str, Any]]) -> str:
    """Format list of active provinces with short aliases and command examples."""
    if not provinces:
        return "Belum ada provinsi aktif yang terdaftar."

    lines = [
        "Provinsi aktif di PantauSembako:",
        "",
    ]
    for prov in provinces:
        alias = _short_alias(prov["code"], prov["slug"])
        default_tag = " [default]" if prov["code"] == DEFAULT_PROVINCE_CODE else ""
        lines.append(f"- {prov['name']} ({prov['code']} / {alias}){default_tag}")

    lines.extend(
        [
            "",
            "Contoh pakai:",
            "/harga jatim",
            "/hemat jabar",
            "/peringatan dki",
            "/cek cabai sumut",
        ]
    )
    return "\n".join(lines)


def format_daily_prices_message(summary: dict[str, Any]) -> str:
    """Format everyday Indonesian summary of all 5 staple food prices for one province."""
    prov_name = _province_name(summary)
    updated = summary.get("updated_at") or "-"
    commodities = summary.get("commodities", [])
    if not commodities:
        return f"Belum ada data harga bahan dapur untuk {prov_name}."

    lines = [
        f"Harga Bahan Dapur {prov_name} ({updated})",
        "Pasar Tradisional vs Pedagang Besar (Grosir)",
        "",
    ]

    for item in commodities:
        status = STATUS_LABELS.get(item["status"], "Stabil")
        unit = item["unit"]
        retail = _rp(item["retail_price_idr"])
        wholesale = _rp(item["wholesale_price_idr"])
        pct = _pct(item["pct_vs_ma7"])
        lines.append(f"- {item['name']} ({status}, {pct} dari minggu lalu)")
        lines.append(f"  Pasar: {retail}/{unit} | Grosir: {wholesale}/{unit}")

    lines.append("")
    lines.append(
        "Ketik /hemat [provinsi] untuk selisih grosir, /cek cabai [provinsi] untuk rincian, atau /provinsi."
    )
    return "\n".join(lines)


def format_savings_message(summary: dict[str, Any]) -> str:
    """Format wholesale savings ranking for MSMEs in one province."""
    prov_name = _province_name(summary)
    updated = summary.get("updated_at") or "-"
    commodities = summary.get("commodities", [])
    if not commodities:
        return f"Belum ada data harga bahan dapur untuk {prov_name}."

    items = [
        c
        for c in commodities
        if c.get("savings_idr") and c["savings_idr"] > 0
    ]
    items.sort(key=lambda c: c.get("savings_pct") or 0.0, reverse=True)

    lines = [
        f"Peluang Hemat Kulakan {prov_name} ({updated})",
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


def format_alerts_message(
    alerts: list[dict[str, Any]],
    province_name: str | None = None,
) -> str:
    """Format active price spike / 30-day high alerts (single province or grouped by province)."""
    scope_label = province_name or "Semua Provinsi Aktif"
    if not alerts:
        if province_name:
            return f"Kabar baik: belum ada lonjakan harga bahan pokok di {province_name} hari ini."
        return "Kabar baik: belum ada lonjakan harga bahan pokok yang perlu diwaspadai hari ini."

    lines = [
        f"Peringatan Harga Bahan Dapur - {scope_label}",
        "Bahan berikut sedang naik cukup tinggi dibanding minggu lalu:",
        "",
    ]

    if province_name:
        for alert in alerts:
            lines.append(f"- {alert['message']}")
        lines.append("")
        lines.append(
            "Tips: ketik /hemat <provinsi> untuk bandingkan grosir, atau /peringatan untuk lihat semua provinsi."
        )
    else:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for alert in alerts:
            group_key = alert.get("province_name") or alert.get("province_code") or "Lainnya"
            grouped.setdefault(group_key, []).append(alert)

        for prov_label, prov_alerts in grouped.items():
            lines.append(f"[{prov_label}]")
            for alert in prov_alerts:
                lines.append(f"- {alert['message']}")
            lines.append("")

        lines.append(
            "Tips: ketik /peringatan <provinsi> untuk cek 1 daerah (misal /peringatan jatim), atau /hemat <provinsi>."
        )

    return "\n".join(lines).strip()


def format_commodity_check_message(
    query: str,
    province_code: str = DEFAULT_PROVINCE_CODE,
) -> str:
    """Find a commodity by partial name/slug and format its fluctuation summary for one province."""
    term = query.strip().lower()
    summary = fetch_dashboard_summary(province_code=province_code)
    prov_name = _province_name(summary)
    commodities = summary.get("commodities", [])
    if not commodities:
        return f"Data harga untuk {prov_name} belum tersedia."

    match = next(
        (
            c
            for c in commodities
            if term in c["name"].lower() or term in c["slug"].lower()
        ),
        None,
    )
    if match is None:
        available = ", ".join(c["name"] for c in commodities)
        return (
            f"Bahan '{query}' belum ditemukan di {prov_name}. "
            f"Bahan yang tersedia: {available}. "
            "Jika ingin cek daerah lain, lihat kode daerah di /provinsi (contoh: /cek cabai jatim)."
        )

    detail = fetch_commodity_detail(
        match["slug"],
        days=30,
        province_code=province_code,
    )
    if detail is None:
        return f"Rincian harga untuk {match['name']} di {prov_name} belum tersedia."

    c = detail["commodity"]
    stats = detail["period_stats"]
    unit = c["unit"]
    status = STATUS_LABELS.get(c["status"], "Stabil")

    lines = [
        f"{c['name']} - {prov_name} ({status})",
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


def format_province_price_ranking(
    commodity_name: str,
    prices: list[dict[str, Any]],
    *,
    cheapest: bool = True,
) -> str:
    """Format cross-province price ranking for one commodity."""
    if not prices:
        return f"Belum ada data harga untuk {commodity_name} saat ini."

    ordered = prices if cheapest else list(reversed(prices))
    label = "Termurah" if cheapest else "Termahal"

    lines = [
        f"{commodity_name} - {label} per Provinsi",
        "",
    ]

    for idx, row in enumerate(ordered, start=1):
        lines.append(
            f"{idx}. {row['province_name']}: {_rp(row['price_idr'])}"
        )

    return "\n".join(lines)


def format_compare_provinces_message(
    summary1: dict[str, Any],
    summary2: dict[str, Any],
    commodity_slug: str | None = None,
) -> str:
    """Format side-by-side price comparison between two provinces."""
    prov1 = _province_name(summary1)
    prov2 = _province_name(summary2)
    commodities1 = summary1.get("commodities", [])
    commodities2 = summary2.get("commodities", [])

    if commodity_slug:
        commodities1 = [c for c in commodities1 if c["slug"] == commodity_slug]
        commodities2 = [c for c in commodities2 if c["slug"] == commodity_slug]

    if not commodities1 and not commodities2:
        return "Belum ada data harga untuk perbandingan ini."

    all_slugs: list[str] = []
    for c in commodities1 + commodities2:
        if c["slug"] not in all_slugs:
            all_slugs.append(c["slug"])

    lines = [
        f"Perbandingan Harga: {prov1} vs {prov2}",
        "",
    ]

    for slug in all_slugs:
        c1 = next((c for c in commodities1 if c["slug"] == slug), None)
        c2 = next((c for c in commodities2 if c["slug"] == slug), None)
        name = (c1 or c2 or {}).get("name", slug)
        unit = (c1 or c2 or {}).get("unit", "")
        price1 = _rp(c1["retail_price_idr"]) if c1 else "belum ada data"
        price2 = _rp(c2["retail_price_idr"]) if c2 else "belum ada data"
        lines.append(f"- {name} ({unit})")
        lines.append(f"  {prov1}: {price1} | {prov2}: {price2}")

    return "\n".join(lines)


def format_price_change_message(
    rows: list[dict[str, Any]],
    commodity_name: str | None = None,
    province_name: str | None = None,
) -> str:
    """Format prev-day price change summary for one or all commodities."""
    if not rows:
        return "Belum ada perubahan harga terdeteksi."

    scope_parts: list[str] = []
    if commodity_name:
        scope_parts.append(commodity_name)
    if province_name:
        scope_parts.append(province_name)
    scope = " - ".join(scope_parts) if scope_parts else "Semua Bahan"

    lines = [
        f"Perubahan Harga {scope}",
        "",
    ]

    for row in rows:
        name = row["commodity_name"]
        prov = row["province_name"]
        price = _rp(row["price_idr"])
        pct = _pct(row["pct_vs_prev_day"])
        lines.append(f"- {name} ({prov}): {price} ({pct} dari kemarin)")

    return "\n".join(lines)


if __name__ == "__main__":
    summary = fetch_dashboard_summary()
    print("=== PREVIEW /provinsi ===")
    print(format_provinces_message(fetch_active_provinces()))
    print("\n=== PREVIEW /harga ===")
    print(format_daily_prices_message(summary))
    print("\n=== PREVIEW /hemat ===")
    print(format_savings_message(summary))
    print("\n=== PREVIEW /peringatan (semua provinsi aktif) ===")
    print(format_alerts_message(fetch_latest_alerts()))
