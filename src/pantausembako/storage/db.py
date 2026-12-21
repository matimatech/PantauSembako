"""Load cleaned daily price records into PostgreSQL using idempotent upserts."""

import os
import logging
import psycopg

from typing import Any
from dotenv import load_dotenv

from pantausembako.ingestion.config import ROOT_DIR

logger = logging.getLogger(__name__) 

UPSERT_SQL = """
INSERT INTO daily_prices (
    price_date,
    commodity_id,
    source,
    market_type,
    province_code,
    price_idr
)
VALUES (
    %(price_date)s,
    %(commodity_id)s,
    %(source)s,
    %(market_type)s,
    %(province_code)s,
    %(price_idr)s
)
ON CONFLICT (price_date, commodity_id, source, market_type, province_code)
DO UPDATE SET
    price_idr = EXCLUDED.price_idr,
    ingested_at = NOW();
"""


def get_database_url() -> str:
    """Load .env from project root and return DATABASE_URL."""
    load_dotenv(ROOT_DIR / ".env")
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Check your .env file.")
    return database_url


def fetch_commodity_ids(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """Return a mapping of commodity slug -> database id."""
    with conn.cursor() as cur:
        cur.execute("SELECT slug, id FROM commodities;")
        return {slug: commodity_id for slug, commodity_id in cur.fetchall()}


def upsert_daily_prices(records: list[dict[str, Any]]) -> int:
    """Upsert cleaned price records into daily_prices in a single transaction."""
    if not records:
        return 0

    with psycopg.connect(get_database_url()) as conn:
        commodity_ids = fetch_commodity_ids(conn)
        params: list[dict[str, Any]] = []
        skipped: dict[str, int] = {}
        for rec in records:
            slug = rec["commodity_slug"]
            commodity_id = commodity_ids.get(slug)
            if commodity_id is None:
                skipped[slug] = skipped.get(slug, 0) + 1
                continue

            params.append(
                {
                    "price_date": rec["price_date"],
                    "commodity_id": commodity_id,
                    "source": rec["source"],
                    "market_type": rec["market_type"],
                    "province_code": rec["province_code"],
                    "price_idr": rec["price_idr"],
                }
            )
        if skipped:
            logger.warning("Skipped unknown commodity slugs: %s", skipped)


        with conn.cursor() as cur:
            cur.executemany(UPSERT_SQL, params)

    return len(params)


if __name__ == "__main__":
    from pantausembako.transform.cleaner import clean_raw_dir

    cleaned = clean_raw_dir()
    loaded = upsert_daily_prices(cleaned)
    print(f"Upserted {loaded} rows into daily_prices.")
