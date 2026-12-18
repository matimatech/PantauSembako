import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from pantausembako.ingestion import config

logger = logging.getLogger(__name__)


def fetch_sp2kp_prices(
    client: httpx.Client,
    start_date: str,
    end_date: str,
) -> dict:
    """Fetch daily province prices from SP2KP using multipart/form-data POST."""
    form_fields = {
        **config.SP2KP_BASE_FORM_DATA,
        "start_date": start_date,
        "end_date": end_date,
    }
    multipart_payload = {key: (None, value) for key, value in form_fields.items()}

    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            response = client.post(config.SP2KP_URL, files=multipart_payload)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            if attempt == config.MAX_RETRIES:
                raise
            wait_sec = 2 ** (attempt - 1)
            logger.warning(
                "SP2KP request failed (attempt %d/%d): %s. Retrying in %ds...",
                attempt,
                config.MAX_RETRIES,
                exc,
                wait_sec,
            )
            time.sleep(wait_sec)

    raise RuntimeError("Unreachable retry state")


def save_raw_json(payload: dict, start_date: str, end_date: str) -> Path:
    """Save raw SP2KP API response with minimal metadata to data/raw."""
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = config.RAW_DATA_DIR / f"sp2kp_sulsel_{end_date}.json"

    wrapped = {
        "metadata": {
            "source": "sp2kp",
            "province_code": config.SP2KP_BASE_FORM_DATA["kode_provinsi"],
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


def run_sp2kp_ingestion(lookback_days: int = config.DEFAULT_LOOKBACK_DAYS) -> Path:
    """Pull Sulawesi Selatan daily prices from SP2KP."""
    end_dt = datetime.now(timezone(timedelta(hours=8))).date()
    start_dt = end_dt - timedelta(days=lookback_days)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    timeout = httpx.Timeout(config.READ_TIMEOUT_SEC, connect=config.CONNECT_TIMEOUT_SEC)

    with httpx.Client(headers=config.SP2KP_HEADERS, timeout=timeout) as client:
        logger.info("Fetching SP2KP Sulawesi Selatan (%s to %s)...", start_str, end_str)
        payload = fetch_sp2kp_prices(client, start_str, end_str)
        output_path = save_raw_json(payload, start_str, end_str)
        variant_count = len(payload.get("data", []))
        logger.info("Saved %d commodity variants to %s", variant_count, output_path.name)
        return output_path


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    run_sp2kp_ingestion()
