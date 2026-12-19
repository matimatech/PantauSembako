import json
import logging
import time
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from pantausembako.ingestion import config

logger = logging.getLogger(__name__)


def fetch_sp2kp_prices(
    client: httpx.Client,
    province_code: str,
    start_date: str,
    end_date: str,
) -> dict:
    """Fetch daily province prices from SP2KP using multipart/form-data POST."""
    form_fields = {
        **config.SP2KP_BASE_FORM_DATA,
        "kode_provinsi": province_code,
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
                "SP2KP request failed (province=%s, attempt %d/%d): %s. Retrying in %ds...",
                province_code,
                attempt,
                config.MAX_RETRIES,
                exc,
                wait_sec,
            )
            time.sleep(wait_sec)

    raise RuntimeError("Unreachable retry state")


def save_raw_json(
    payload: dict,
    province_code: str,
    start_date: str,
    end_date: str,
) -> Path:
    """Save raw SP2KP API response with province metadata to data/raw."""
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = config.RAW_DATA_DIR / f"sp2kp_{province_code}_{end_date}.json"

    wrapped = {
        "metadata": {
            "source": "sp2kp",
            "province_code": province_code,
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


def run_sp2kp_ingestion(
    lookback_days: int = config.DEFAULT_LOOKBACK_DAYS,
    provinces: Sequence[dict[str, str | int]] = config.PROVINCES,
) -> list[Path]:
    """Pull daily prices from SP2KP for all active provinces."""
    end_dt = datetime.now(timezone(timedelta(hours=8))).date()
    start_dt = end_dt - timedelta(days=lookback_days)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    timeout = httpx.Timeout(config.READ_TIMEOUT_SEC, connect=config.CONNECT_TIMEOUT_SEC)
    saved_files: list[Path] = []
    failed_provinces: list[str] = []

    with httpx.Client(headers=config.SP2KP_HEADERS, timeout=timeout) as client:
        for idx, prov in enumerate(provinces):
            prov_code = str(prov["code"])
            prov_name = str(prov["name"])
            logger.info(
                "Fetching SP2KP %s [%s] (%s to %s)...",
                prov_name,
                prov_code,
                start_str,
                end_str,
            )
            try:
                payload = fetch_sp2kp_prices(client, prov_code, start_str, end_str)
                output_path = save_raw_json(payload, prov_code, start_str, end_str)
                variant_count = len(payload.get("data", []))
                logger.info(
                    "Saved %d commodity variants to %s", variant_count, output_path.name
                )
                saved_files.append(output_path)
            except Exception:
                logger.exception(
                    "SP2KP ingestion failed for province=%s (%s)", prov_code, prov_name
                )
                failed_provinces.append(prov_code)

            if idx < len(provinces) - 1:
                time.sleep(config.REQUEST_DELAY_SECONDS)

    if failed_provinces:
        logger.warning("SP2KP partial failures: %s", ", ".join(failed_provinces))
    if not saved_files:
        raise RuntimeError("SP2KP ingestion failed for all active provinces.")

    return saved_files


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    run_sp2kp_ingestion()
