import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from pantausembako.ingestion import config

logger = logging.getLogger(__name__)


def fetch_pihps_market(
    client: httpx.Client,
    market_type_id: int,
    start_date: str,
    end_date: str,
) -> dict:
    """Fetch daily price grid from PIHPS for one market type with simple retry."""
    params = {
        "price_type_id": market_type_id,
        "comcat_id": "",
        "province_id": config.PIHPS_PROVINCE_CODE,
        "regency_id": "",
        "market_id": "",
        "tipe_laporan": config.PIHPS_REPORT_TYPE,
        "start_date": start_date,
        "end_date": end_date,
    }

    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            response = client.get(config.PIHPS_URL, params=params)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            if attempt == config.MAX_RETRIES:
                raise
            wait_sec = 2 ** (attempt - 1)
            logger.warning(
                "PIHPS request failed (attempt %d/%d): %s. Retrying in %ds...",
                attempt,
                config.MAX_RETRIES,
                exc,
                wait_sec,
            )
            time.sleep(wait_sec)

    raise RuntimeError("Unreachable retry state")


def save_raw_json(
    payload: dict,
    market_label: str,
    start_date: str,
    end_date: str,
) -> Path:
    """Save raw API response with minimal metadata to data/raw."""
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = config.RAW_DATA_DIR / f"pihps_{market_label}_{end_date}.json"

    wrapped = {
        "metadata": {
            "source": "pihps",
            "market_type": market_label,
            "province_code": config.PIHPS_PROVINCE_CODE,
            "start_date": start_date,
            "end_date": end_date,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        },
        "payload": payload,
    }
    output_path.write_text(
        json.dumps(wrapped, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_path


def run_pihps_ingestion(lookback_days: int = config.DEFAULT_LOOKBACK_DAYS) -> list[Path]:
    """Pull Sulawesi Selatan daily prices for all configured PIHPS market types."""
    end_dt = datetime.now(timezone(timedelta(hours=8))).date()
    start_dt = end_dt - timedelta(days=lookback_days)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    timeout = httpx.Timeout(config.READ_TIMEOUT_SEC, connect=config.CONNECT_TIMEOUT_SEC)
    saved_files: list[Path] = []

    with httpx.Client(headers=config.PIHPS_HEADERS, timeout=timeout) as client:
        markets = list(config.PIHPS_MARKET_TYPES.items())
        for idx, (market_label, market_type_id) in enumerate(markets):
            logger.info(
                "Fetching PIHPS %s (%s to %s)...",
                market_label,
                start_str,
                end_str,
            )
            payload = fetch_pihps_market(client, market_type_id, start_str, end_str)
            output_path = save_raw_json(payload, market_label, start_str, end_str)
            row_count = len(payload.get("data", []))
            logger.info("Saved %d rows to %s", row_count, output_path.name)
            saved_files.append(output_path)

            if idx < len(markets) - 1:
                time.sleep(config.REQUEST_DELAY_SECONDS)

    return saved_files


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    run_pihps_ingestion()
