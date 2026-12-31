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


def run_etl_stage() -> tuple[int, int, bool]:
    """Transform today's raw files -> upsert -> evaluate alerts -> notify.

    Returns (rows_upserted, num_alerts, telegram_sent). Assumes raw PIHPS/SP2KP
    files for today already exist in data/raw/ (produced by the ingestion stages).
    """
    target_date = datetime.now(WITA_TZ).date().isoformat()
    records = clean_raw_dir(target_date=target_date)
    logger.info("Cleaned %d records for %s", len(records), target_date)

    loaded = upsert_daily_prices(records)

    new_alerts = evaluate_and_save_alerts()
    for alert in new_alerts:
        logger.warning("Alert [%s]: %s", alert["province_name"], alert["message"])

    notified = False
    if new_alerts:
        try:
            notified = notify_alerts(new_alerts)
        except Exception:
            logger.exception("Failed to send Telegram alert notification")

    return loaded, len(new_alerts), notified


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

    # 2-5. Transform -> load -> alerts -> notify
    loaded, n_alerts, notified = run_etl_stage()

    elapsed = time.monotonic() - started_at

    if failed_sources:
        logger.warning(
            "Pipeline finished with partial failures (%s) | upserted=%d | alerts=%d | telegram=%s | elapsed=%.2fs",
            ", ".join(failed_sources),
            loaded,
            n_alerts,
            notified,
            elapsed,
        )
        return False

    logger.info(
        "Pipeline succeeded | upserted=%d | alerts=%d | telegram=%s | elapsed=%.2fs",
        loaded,
        n_alerts,
        notified,
        elapsed,
    )
    return True


def _run_ingest_pihps() -> None:
    """Stage 1: PIHPS ingestion only. Runs from a residential-IP self-hosted
    runner because bi.go.id's WAF blocks GitHub Actions datacenter IPs from
    /hargapangan/* (returns a static HTML page, no JSON). Writes raw files to
    data/raw/; the hosted etl stage consumes them via artifact."""
    run_pihps_ingestion()


def _run_etl() -> int:
    """Stage 2: SP2KP ingestion + transform + load + alerts. Runs on GitHub-
    hosted runner. PIHPS raw files for today must already be in data/raw/
    (downloaded from the pihps job's artifact); SP2KP is ingested here."""
    started_at = time.monotonic()
    failed = False
    try:
        run_sp2kp_ingestion()
    except Exception:
        logger.exception("Ingestion failed for source=sp2kp")
        failed = True

    loaded, n_alerts, notified = run_etl_stage()
    elapsed = time.monotonic() - started_at
    logger.info(
        "ETL stage finished | upserted=%d | alerts=%d | telegram=%s | elapsed=%.2fs",
        loaded,
        n_alerts,
        notified,
        elapsed,
    )
    return 1 if failed else 0


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage == "ingest-pihps":
        _run_ingest_pihps()
    elif stage == "etl":
        sys.exit(_run_etl())
    elif stage == "all":
        sys.exit(0 if run_daily_pipeline() else 1)
    else:
        print(f"Unknown stage: {stage!r}. Use: ingest-pihps | etl | all", file=sys.stderr)
        sys.exit(2)
