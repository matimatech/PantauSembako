"""Daily ETL entrypoint: ingest PIHPS & SP2KP -> clean -> upsert -> evaluate alerts."""

from datetime import datetime, timedelta, timezone
import logging
import sys
import time

from pantausembako.analytics.alerts import evaluate_and_save_alerts
from pantausembako.bot.notifier import notify_alerts
from pantausembako.ingestion.pihps import run_pihps_ingestion
from pantausembako.ingestion.sp2kp import run_sp2kp_ingestion
from pantausembako.storage.db import upsert_daily_prices
from pantausembako.transform.cleaner import clean_raw_dir

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pantausembako.pipeline")


WITA_TZ = timezone(timedelta(hours=8))


def run_daily_pipeline() -> bool:
    """Run the full daily ETL pipeline. Returns True if all sources succeeded."""
    started_at = time.monotonic()
    target_date = datetime.now(WITA_TZ).date().isoformat()
    failed_sources: list[str] = []

    logger.info("Starting daily pipeline for %s", target_date)

    # 1. Ingestion (isolated per source so one outage does not block the other)
    for source_name, ingest_fn in (
        ("pihps", run_pihps_ingestion),
        ("sp2kp", run_sp2kp_ingestion),
    ):
        try:
            ingest_fn()
        except Exception:
            logger.exception("Ingestion failed for source=%s", source_name)
            failed_sources.append(source_name)

    # 2. Transform (only process today's raw files)
    records = clean_raw_dir(target_date=target_date)
    logger.info("Cleaned %d records for %s", len(records), target_date)

    # 3. Load (idempotent upsert into PostgreSQL)
    loaded = upsert_daily_prices(records)

    # 4. Evaluate alert rules (with 3-day cooldown per province)
    new_alerts = evaluate_and_save_alerts()
    for alert in new_alerts:
        logger.warning("Alert [%s]: %s", alert["province_name"], alert["message"])

    # 5. Send Telegram notification if new alerts exist and bot is configured
    notified = False
    if new_alerts:
        try:
            notified = notify_alerts(new_alerts)
        except Exception:
            logger.exception("Failed to send Telegram alert notification")

    elapsed = time.monotonic() - started_at

    if failed_sources:
        logger.warning(
            "Pipeline finished with partial failures (%s) | upserted=%d | alerts=%d | telegram=%s | elapsed=%.2fs",
            ", ".join(failed_sources),
            loaded,
            len(new_alerts),
            notified,
            elapsed,
        )
        return False

    logger.info(
        "Pipeline succeeded | upserted=%d | alerts=%d | telegram=%s | elapsed=%.2fs",
        loaded,
        len(new_alerts),
        notified,
        elapsed,
    )
    return True


if __name__ == "__main__":
    ok = run_daily_pipeline()
    sys.exit(0 if ok else 1)
