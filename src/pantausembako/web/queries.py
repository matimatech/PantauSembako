"""Read-only database queries that power the UMKM web dashboard."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pantausembako.storage.db import get_database_url

SUMMARY_SQL = """
SELECT
    s.price_date,
    s.commodity_slug,
    s.commodity_name,
    s.unit,
    s.pihps_wholesale_idr,
    s.pihps_retail_idr,
    s.sp2kp_retail_idr,
    s.wholesale_retail_spread_idr,
    s.wholesale_retail_spread_pct,
    s.pihps_retail_pct_ma7,
    s.sp2kp_retail_pct_ma7,
    m.prev_day_price,
    m.pct_vs_prev_day,
    m.ma7_prev,
    m.is_30d_high
FROM v_latest_market_summary s
LEFT JOIN v_daily_price_metrics m
    ON m.price_date = s.price_date
    AND m.commodity_slug = s.commodity_slug
    AND m.source = 'pihps'
    AND m.market_type = 'traditional_market'
ORDER BY s.commodity_name;
"""

SPARKLINE_SQL = """
SELECT commodity_slug, price_date, price_idr
FROM v_daily_price_metrics
WHERE source = 'pihps'
  AND market_type = 'traditional_market'
  AND price_date >= (SELECT MAX(price_date) FROM daily_prices) - (%s - 1)
ORDER BY commodity_slug, price_date;
"""

LATEST_ALERTS_SQL = """
SELECT
    c.slug AS commodity_slug,
    c.name AS commodity_name,
    a.alert_date,
    a.source,
    a.market_type,
    a.rule_code,
    a.price_idr,
    a.pct_change,
    a.message
FROM price_alerts a
JOIN commodities c ON c.id = a.commodity_id
WHERE a.alert_date = (SELECT MAX(price_date) FROM daily_prices)
ORDER BY a.pct_change DESC NULLS LAST, a.id;
"""

COMMODITY_HISTORY_SQL = """
SELECT price_date, source, market_type, price_idr
FROM v_daily_price_metrics
WHERE commodity_slug = %s
  AND price_date >= (SELECT MAX(price_date) FROM daily_prices) - (%s - 1)
ORDER BY price_date;
"""

COMMODITY_ALERTS_SQL = """
SELECT alert_date, source, market_type, rule_code, price_idr, pct_change, message
FROM price_alerts a
JOIN commodities c ON c.id = a.commodity_id
WHERE c.slug = %s
ORDER BY a.alert_date DESC, a.id DESC
LIMIT 6;
"""


def _to_float(value: Decimal | float | int | None) -> float | None:
    return float(value) if value is not None else None


def _to_iso(value: date | None) -> str | None:
    return value.isoformat() if value is not None else None


def _classify_status(pct_ma7: float | None, is_30d_high: bool) -> str:
    """Classify commodity urgency for UMKM card sorting and badges."""
    if pct_ma7 is None:
        return "stable"
    if pct_ma7 >= 10.0 or (is_30d_high and pct_ma7 >= 5.0):
        return "spike"
    if pct_ma7 >= 4.0:
        return "watch"
    if pct_ma7 <= -3.0:
        return "down"
    return "stable"


def _status_rank(status: str) -> int:
    return {"spike": 0, "watch": 1, "stable": 2, "down": 3}.get(status, 2)


def fetch_dashboard_summary(sparkline_days: int = 14) -> dict[str, Any]:
    """Return latest commodity cards, sparklines, and active alerts."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(SUMMARY_SQL)
            summary_rows = cur.fetchall()

            cur.execute(SPARKLINE_SQL, (sparkline_days,))
            sparkline_rows = cur.fetchall()

            cur.execute(LATEST_ALERTS_SQL)
            alert_rows = cur.fetchall()

    sparklines: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sparkline_rows:
        sparklines[row["commodity_slug"]].append(
            {"date": _to_iso(row["price_date"]), "price": row["price_idr"]}
        )

    alerts_by_slug: dict[str, list[dict[str, Any]]] = defaultdict(list)
    alerts: list[dict[str, Any]] = []
    for row in alert_rows:
        item = {
            "commodity_slug": row["commodity_slug"],
            "commodity_name": row["commodity_name"],
            "alert_date": _to_iso(row["alert_date"]),
            "source": row["source"],
            "market_type": row["market_type"],
            "rule_code": row["rule_code"],
            "price_idr": row["price_idr"],
            "pct_change": _to_float(row["pct_change"]),
            "message": row["message"],
        }
        alerts.append(item)
        alerts_by_slug[row["commodity_slug"]].append(item)

    commodities: list[dict[str, Any]] = []
    updated_at: str | None = None

    for row in summary_rows:
        updated_at = updated_at or _to_iso(row["price_date"])
        retail = row["pihps_retail_idr"]
        prev_day = row["prev_day_price"]
        pct_ma7 = _to_float(row["pihps_retail_pct_ma7"])
        is_30d_high = bool(row["is_30d_high"])
        status = _classify_status(pct_ma7, is_30d_high)

        commodities.append(
            {
                "slug": row["commodity_slug"],
                "name": row["commodity_name"],
                "unit": row["unit"],
                "status": status,
                "is_30d_high": is_30d_high,
                "retail_price_idr": retail,
                "prev_day_price_idr": prev_day,
                "diff_prev_day_idr": (
                    retail - prev_day
                    if retail is not None and prev_day is not None
                    else None
                ),
                "pct_vs_prev_day": _to_float(row["pct_vs_prev_day"]),
                "ma7_prev_idr": row["ma7_prev"],
                "pct_vs_ma7": pct_ma7,
                "wholesale_price_idr": row["pihps_wholesale_idr"],
                "sp2kp_price_idr": row["sp2kp_retail_idr"],
                "savings_idr": row["wholesale_retail_spread_idr"],
                "savings_pct": _to_float(row["wholesale_retail_spread_pct"]),
                "sparkline": sparklines.get(row["commodity_slug"], []),
                "active_alerts": alerts_by_slug.get(row["commodity_slug"], []),
            }
        )

    commodities.sort(
        key=lambda c: (_status_rank(c["status"]), -(c["pct_vs_ma7"] or 0.0))
    )

    return {
        "updated_at": updated_at,
        "alerts": alerts,
        "commodities": commodities,
    }


def fetch_commodity_detail(slug: str, days: int = 30) -> dict[str, Any] | None:
    """Return full daily price history and summary stats for one commodity."""
    summary = fetch_dashboard_summary(sparkline_days=14)
    commodity = next((c for c in summary["commodities"] if c["slug"] == slug), None)
    if commodity is None:
        return None

    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(COMMODITY_HISTORY_SQL, (slug, days))
            history_rows = cur.fetchall()

            cur.execute(COMMODITY_ALERTS_SQL, (slug,))
            alert_rows = cur.fetchall()

    by_date: dict[str, dict[str, Any]] = {}
    retail_prices: list[int] = []

    for row in history_rows:
        date_str = _to_iso(row["price_date"])
        if date_str is None:
            continue
        point = by_date.setdefault(
            date_str,
            {"date": date_str, "traditional": None, "wholesale": None, "sp2kp": None},
        )
        if row["source"] == "pihps" and row["market_type"] == "traditional_market":
            point["traditional"] = row["price_idr"]
            if row["price_idr"] is not None:
                retail_prices.append(row["price_idr"])
        elif row["source"] == "pihps" and row["market_type"] == "big_market":
            point["wholesale"] = row["price_idr"]
        elif row["source"] == "sp2kp" and row["market_type"] == "retail_province":
            point["sp2kp"] = row["price_idr"]

    history = [by_date[d] for d in sorted(by_date)]
    period_stats = {
        "days": len(history),
        "min_retail_idr": min(retail_prices) if retail_prices else None,
        "max_retail_idr": max(retail_prices) if retail_prices else None,
        "avg_retail_idr": (
            round(sum(retail_prices) / len(retail_prices)) if retail_prices else None
        ),
    }

    recent_alerts = [
        {
            "alert_date": _to_iso(row["alert_date"]),
            "source": row["source"],
            "market_type": row["market_type"],
            "rule_code": row["rule_code"],
            "price_idr": row["price_idr"],
            "pct_change": _to_float(row["pct_change"]),
            "message": row["message"],
        }
        for row in alert_rows
    ]

    return {
        "updated_at": summary["updated_at"],
        "commodity": commodity,
        "period_stats": period_stats,
        "history": history,
        "recent_alerts": recent_alerts,
    }
