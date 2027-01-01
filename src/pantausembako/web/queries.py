"""Read-only database queries that power the UMKM web dashboard."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pantausembako.ingestion.config import DEFAULT_PROVINCE_CODE
from pantausembako.storage.db import get_database_url

PROVINCE_ALIASES: dict[str, str] = {
    "sulsel": "73",
    "makassar": "73",
    "dki": "31",
    "jakarta": "31",
    "jabar": "32",
    "bandung": "32",
    "jateng": "33",
    "semarang": "33",
    "jatim": "35",
    "surabaya": "35",
    "sumut": "12",
    "medan": "12",
}

ACTIVE_PROVINCES_SQL = """
SELECT code, slug, name, pihps_province_id
FROM provinces
WHERE is_active = TRUE
ORDER BY CASE WHEN code = %s THEN 0 ELSE 1 END, name;
"""

SUMMARY_SQL = """
SELECT
    s.province_code,
    s.province_name,
    s.price_date,
    s.commodity_slug,
    s.commodity_name,
    s.unit,
    s.pihps_wholesale_idr,
    s.pihps_wholesale_date,
    s.pihps_retail_idr,
    s.pihps_retail_date,
    s.sp2kp_retail_idr,
    s.sp2kp_retail_date,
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
    ON m.province_code = s.province_code
    AND m.price_date = s.pihps_retail_date
    AND m.commodity_slug = s.commodity_slug
    AND m.source = 'pihps'
    AND m.market_type = 'traditional_market'
WHERE s.province_code = %s
ORDER BY s.commodity_name;
"""

SPARKLINE_SQL = """
WITH latest_per_commodity AS (
    SELECT commodity_slug, MAX(price_date) AS max_date
    FROM v_daily_price_metrics
    WHERE province_code = %s
      AND source = 'pihps'
      AND market_type = 'traditional_market'
      AND price_idr IS NOT NULL
    GROUP BY commodity_slug
)

SELECT m.commodity_slug, m.price_date, m.price_idr
FROM v_daily_price_metrics m
JOIN latest_per_commodity latest
    ON latest.commodity_slug = m.commodity_slug
   AND m.price_date >= latest.max_date - (%s - 1)
WHERE m.province_code = %s
  AND m.source = 'pihps'
  AND m.market_type = 'traditional_market'
ORDER BY m.commodity_slug, m.price_date;
"""

LATEST_ALERTS_SQL = """
WITH latest_per_province AS (
    SELECT province_code, MAX(price_date) AS max_date
    FROM daily_prices
    WHERE price_idr IS NOT NULL
    GROUP BY province_code
)
SELECT
    a.province_code,
    COALESCE(p.name, a.province_code) AS province_name,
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
JOIN latest_per_province lp
    ON lp.province_code = a.province_code
    AND lp.max_date = a.alert_date
JOIN commodities c ON c.id = a.commodity_id
LEFT JOIN provinces p ON p.code = a.province_code
WHERE (%s::TEXT IS NULL OR a.province_code = %s)
  AND COALESCE(p.is_active, TRUE)
ORDER BY a.province_code, a.pct_change DESC NULLS LAST, a.id;
"""

COMMODITY_HISTORY_SQL = """
SELECT price_date, source, market_type, price_idr
FROM v_daily_price_metrics
WHERE province_code = %s
  AND commodity_slug = %s
  AND price_date >= (
      SELECT MAX(dp.price_date)
      FROM daily_prices dp
      JOIN commodities c ON c.id = dp.commodity_id
      WHERE dp.province_code = %s
        AND c.slug = %s
        AND dp.price_idr IS NOT NULL
  ) - (%s - 1)
ORDER BY price_date;
"""

COMMODITY_ALERTS_SQL = """
SELECT alert_date, source, market_type, rule_code, price_idr, pct_change, message
FROM price_alerts a
JOIN commodities c ON c.id = a.commodity_id
WHERE a.province_code = %s
  AND c.slug = %s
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


def fetch_active_provinces() -> list[dict[str, Any]]:
    """Return all active provinces with the default province listed first."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(ACTIVE_PROVINCES_SQL, (DEFAULT_PROVINCE_CODE,))
            return [
                {
                    "code": row["code"],
                    "slug": row["slug"],
                    "name": row["name"],
                }
                for row in cur.fetchall()
            ]


def resolve_province(query: str | None = None) -> dict[str, Any] | None:
    """Resolve a BPS code, slug, alias, or partial province name into an active province."""
    provinces = fetch_active_provinces()
    if not provinces:
        return None

    term = (query or "").strip().lower()
    if not term:
        return next(
            (p for p in provinces if p["code"] == DEFAULT_PROVINCE_CODE),
            provinces[0],
        )

    normalized = term.replace("-", "_").replace(" ", "_")
    alias_code = PROVINCE_ALIASES.get(term) or PROVINCE_ALIASES.get(normalized)
    if alias_code:
        return next((p for p in provinces if p["code"] == alias_code), None)

    for prov in provinces:
        if (
            term == prov["code"].lower()
            or normalized == prov["slug"].lower()
            or term == prov["name"].lower()
        ):
            return prov

    if len(term) >= 3:
        for prov in provinces:
            if term in prov["name"].lower() or normalized in prov["slug"].lower():
                return prov

    return None


def fetch_latest_alerts(province_code: str | None = None) -> list[dict[str, Any]]:
    """Return latest-date alerts across all active provinces (or one specific province)."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(LATEST_ALERTS_SQL, (province_code, province_code))
            rows = cur.fetchall()

    return [
        {
            "province_code": row["province_code"],
            "province_name": row["province_name"],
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
        for row in rows
    ]


def fetch_dashboard_summary(
    sparkline_days: int = 14,
    province_code: str = DEFAULT_PROVINCE_CODE,
) -> dict[str, Any]:
    """Return latest commodity cards, sparklines, and active alerts for one province."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(ACTIVE_PROVINCES_SQL, (DEFAULT_PROVINCE_CODE,))
            provinces = [
                {"code": r["code"], "slug": r["slug"], "name": r["name"]}
                for r in cur.fetchall()
            ]

            cur.execute(SUMMARY_SQL, (province_code,))
            summary_rows = cur.fetchall()

            cur.execute(SPARKLINE_SQL, (province_code, sparkline_days, province_code))
            sparkline_rows = cur.fetchall()

            cur.execute(LATEST_ALERTS_SQL, (province_code, province_code))
            alert_rows = cur.fetchall()

    current_province = next(
        (p for p in provinces if p["code"] == province_code),
        {"code": province_code, "slug": province_code, "name": province_code},
    )

    sparklines: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sparkline_rows:
        sparklines[row["commodity_slug"]].append(
            {"date": _to_iso(row["price_date"]), "price": row["price_idr"]}
        )

    alerts_by_slug: dict[str, list[dict[str, Any]]] = defaultdict(list)
    alerts: list[dict[str, Any]] = []
    for row in alert_rows:
        item = {
            "province_code": row["province_code"],
            "province_name": row["province_name"],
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
        row_date = _to_iso(row["price_date"])
        if row_date is not None and (updated_at is None or row_date > updated_at):
            updated_at = row_date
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
                "price_date": _to_iso(row["price_date"]),
                "retail_price_date": _to_iso(row["pihps_retail_date"]),
                "wholesale_price_date": _to_iso(row["pihps_wholesale_date"]),
                "sp2kp_price_date": _to_iso(row["sp2kp_retail_date"]),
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
        "province": current_province,
        "provinces": provinces,
        "updated_at": updated_at,
        "alerts": alerts,
        "commodities": commodities,
    }


def fetch_commodity_detail(
    slug: str,
    days: int = 30,
    province_code: str = DEFAULT_PROVINCE_CODE,
) -> dict[str, Any] | None:
    """Return full daily price history and summary stats for one commodity in a province."""
    summary = fetch_dashboard_summary(sparkline_days=14, province_code=province_code)
    commodity = next((c for c in summary["commodities"] if c["slug"] == slug), None)
    if commodity is None:
        return None

    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                COMMODITY_HISTORY_SQL,
                (province_code, slug, province_code, slug, days),
            )
            history_rows = cur.fetchall()

            cur.execute(COMMODITY_ALERTS_SQL, (province_code, slug))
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
        "province": summary["province"],
        "updated_at": summary["updated_at"],
        "commodity": commodity,
        "period_stats": period_stats,
        "history": history,
        "recent_alerts": recent_alerts,
    }


CROSS_PROVINCE_PRICES_SQL = """
WITH latest_per_province AS (
    SELECT province_code, MAX(price_date) AS max_date
    FROM v_daily_price_metrics
    WHERE commodity_slug = %s
      AND source = 'pihps'
      AND market_type = 'traditional_market'
      AND price_idr IS NOT NULL
    GROUP BY province_code
)
SELECT
    m.province_code,
    COALESCE(p.name, m.province_code) AS province_name,
    m.price_idr,
    m.price_date
FROM v_daily_price_metrics m
JOIN latest_per_province lp
    ON lp.province_code = m.province_code
   AND lp.max_date = m.price_date
LEFT JOIN provinces p ON p.code = m.province_code
WHERE m.commodity_slug = %s
  AND m.source = 'pihps'
  AND m.market_type = 'traditional_market'
  AND m.price_idr IS NOT NULL
  AND COALESCE(p.is_active, TRUE)
ORDER BY m.price_idr ASC;
"""


def fetch_commodity_prices_across_provinces(
    commodity_slug: str,
) -> list[dict[str, Any]]:
    """Return latest PIHPS traditional-market retail price for one commodity across all active provinces, cheapest first."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(CROSS_PROVINCE_PRICES_SQL, (commodity_slug, commodity_slug))
            return [
                {
                    "province_code": row["province_code"],
                    "province_name": row["province_name"],
                    "price_idr": row["price_idr"],
                    "price_date": _to_iso(row["price_date"]),
                }
                for row in cur.fetchall()
            ]


PRICE_CHANGE_SQL = """
WITH latest_per_series AS (
    SELECT province_code, commodity_slug, MAX(price_date) AS max_date
    FROM v_daily_price_metrics
    WHERE source = 'pihps'
      AND market_type = 'traditional_market'
      AND price_idr IS NOT NULL
      AND (%s::TEXT IS NULL OR commodity_slug = %s)
      AND (%s::TEXT IS NULL OR province_code = %s)
    GROUP BY province_code, commodity_slug
)
SELECT
    m.province_code,
    COALESCE(p.name, m.province_code) AS province_name,
    m.commodity_slug,
    m.commodity_name,
    m.unit,
    m.price_idr,
    m.prev_day_price,
    m.pct_vs_prev_day,
    m.price_date
FROM v_daily_price_metrics m
JOIN latest_per_series lp
    ON lp.province_code = m.province_code
   AND lp.commodity_slug = m.commodity_slug
   AND lp.max_date = m.price_date
LEFT JOIN provinces p ON p.code = m.province_code
WHERE m.source = 'pihps'
  AND m.market_type = 'traditional_market'
  AND m.price_idr IS NOT NULL
  AND COALESCE(p.is_active, TRUE)
ORDER BY m.pct_vs_prev_day DESC NULLS LAST;
"""


def fetch_price_change(
    commodity_slug: str | None = None,
    province_code: str | None = None,
) -> list[dict[str, Any]]:
    """Return latest prev-day price change for one or all commodities across active provinces."""
    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                PRICE_CHANGE_SQL,
                (commodity_slug, commodity_slug, province_code, province_code),
            )
            return [
                {
                    "province_code": row["province_code"],
                    "province_name": row["province_name"],
                    "commodity_slug": row["commodity_slug"],
                    "commodity_name": row["commodity_name"],
                    "unit": row["unit"],
                    "price_idr": row["price_idr"],
                    "prev_day_price": row["prev_day_price"],
                    "pct_vs_prev_day": _to_float(row["pct_vs_prev_day"]),
                    "price_date": _to_iso(row["price_date"]),
                }
                for row in cur.fetchall()
            ]
