"""Evaluate daily price alert rules with 3-day cooldown and persist to PostgreSQL."""

from datetime import date
from decimal import Decimal
from typing import Any

import psycopg
from psycopg.rows import dict_row

from pantausembako.storage.db import get_database_url

SPIKE_THRESHOLD_PCT = Decimal("10.0")
HIGH_MIN_CHANGE_PCT = Decimal("5.0")
COOLDOWN_DAYS = 3

MARKET_LABELS: dict[tuple[str, str], str] = {
    ("pihps", "big_market"): "PIHPS Grosir",
    ("pihps", "traditional_market"): "PIHPS Pasar Tradisional",
    ("sp2kp", "retail_province"): "SP2KP Provinsi",
}

LATEST_METRICS_SQL = """
SELECT
    price_date,
    commodity_id,
    commodity_slug,
    commodity_name,
    unit,
    source,
    market_type,
    price_idr,
    ma7_prev,
    pct_vs_ma7,
    max_30d_prev,
    is_30d_high
FROM v_daily_price_metrics
WHERE price_date = (SELECT MAX(price_date) FROM daily_prices);
"""

COOLDOWN_CHECK_SQL = """
SELECT 1
FROM price_alerts
WHERE commodity_id = %(commodity_id)s
  AND source = %(source)s
  AND market_type = %(market_type)s
  AND rule_code = %(rule_code)s
  AND alert_date >= %(alert_date)s - (%(cooldown_days)s * INTERVAL '1 day')
LIMIT 1;
"""

INSERT_ALERT_SQL = """
INSERT INTO price_alerts (
    alert_date,
    commodity_id,
    source,
    market_type,
    rule_code,
    price_idr,
    reference_price_idr,
    pct_change,
    message
)
VALUES (
    %(alert_date)s,
    %(commodity_id)s,
    %(source)s,
    %(market_type)s,
    %(rule_code)s,
    %(price_idr)s,
    %(reference_price_idr)s,
    %(pct_change)s,
    %(message)s
)
ON CONFLICT (alert_date, commodity_id, source, market_type, rule_code)
DO NOTHING;
"""


def build_candidate_alerts(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Return triggered alert payloads (before cooldown check) for one metric row."""
    alerts: list[dict[str, Any]] = []
    pct_ma7 = row["pct_vs_ma7"]
    if pct_ma7 is None:
        return alerts

    label = MARKET_LABELS.get((row["source"], row["market_type"]), row["market_type"])
    price_fmt = f"Rp{row['price_idr']:,}".replace(",", ".")

    if pct_ma7 >= SPIKE_THRESHOLD_PCT:
        ma7_fmt = f"Rp{row['ma7_prev']:,}".replace(",", ".")
        alerts.append(
            {
                "alert_date": row["price_date"],
                "commodity_id": row["commodity_id"],
                "source": row["source"],
                "market_type": row["market_type"],
                "rule_code": "SPIKE_MA7",
                "price_idr": row["price_idr"],
                "reference_price_idr": row["ma7_prev"],
                "pct_change": pct_ma7,
                "message": (
                    f"[LONJAKAN] {row['commodity_name']} ({label}): "
                    f"{price_fmt}/{row['unit']} (+{pct_ma7}% vs MA7 {ma7_fmt})"
                ),
            }
        )

    if row["is_30d_high"] and pct_ma7 >= HIGH_MIN_CHANGE_PCT:
        max_fmt = f"Rp{row['max_30d_prev']:,}".replace(",", ".")
        alerts.append(
            {
                "alert_date": row["price_date"],
                "commodity_id": row["commodity_id"],
                "source": row["source"],
                "market_type": row["market_type"],
                "rule_code": "NEW_30D_HIGH",
                "price_idr": row["price_idr"],
                "reference_price_idr": row["max_30d_prev"],
                "pct_change": pct_ma7,
                "message": (
                    f"[REKOR 30H] {row['commodity_name']} ({label}): "
                    f"{price_fmt}/{row['unit']} (melewati rekor {max_fmt}, +{pct_ma7}% vs MA7)"
                ),
            }
        )

    return alerts


def is_in_cooldown(
    cur: psycopg.Cursor[Any],
    alert: dict[str, Any],
    cooldown_days: int = COOLDOWN_DAYS,
) -> bool:
    """Check if the same commodity, market, and rule already fired within cooldown_days."""
    cur.execute(
        COOLDOWN_CHECK_SQL,
        {
            "commodity_id": alert["commodity_id"],
            "source": alert["source"],
            "market_type": alert["market_type"],
            "rule_code": alert["rule_code"],
            "alert_date": alert["alert_date"],
            "cooldown_days": cooldown_days,
        },
    )
    return cur.fetchone() is not None


def evaluate_and_save_alerts() -> list[dict[str, Any]]:
    """Evaluate latest daily metrics, apply 3-day cooldown, and save new alerts."""
    created_alerts: list[dict[str, Any]] = []

    with psycopg.connect(get_database_url(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(LATEST_METRICS_SQL)
            rows = cur.fetchall()

            for row in rows:
                for alert in build_candidate_alerts(row):
                    if is_in_cooldown(cur, alert):
                        continue
                    cur.execute(INSERT_ALERT_SQL, alert)
                    if cur.rowcount > 0:
                        created_alerts.append(alert)

    return created_alerts


if __name__ == "__main__":
    new_alerts = evaluate_and_save_alerts()
    print(f"New alerts triggered: {len(new_alerts)}")
    for item in new_alerts:
        print(f"  - {item['message']}")
