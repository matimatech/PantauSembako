import json
import logging
import time
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from pantausembako.ingestion import config

logger = logging.getLogger(__name__)

def fetch_pihps_market(
    client: httpx.Client,
    province_id: int,
    market_type_id: int,
    start_date: str,
    end_date: str,
) -> dict:
    """Fetch daily price grid from PIHPS for one province and market type with retry."""
    params = {
        "price_type_id": market_type_id,
        "comcat_id": "",
        "province_id": province_id,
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
            # PIHPS can return an HTML denial page with HTTP 200.
            try:
                return response.json()
            except ValueError as exc:
                snippet = " ".join(response.text.split())[:120]
                raise ValueError(
                    "PIHPS returned non-JSON response "
                    f"(status={response.status_code}, "
                    f"content_type={response.headers.get('content-type', 'unknown')}, "
                    f"body={snippet!r})"
                ) from exc
        except (httpx.HTTPError, ValueError) as exc:
            if attempt == config.MAX_RETRIES:
                raise
            wait_sec = 2 ** (attempt - 1)
            logger.warning(
                "PIHPS request failed (province_id=%d, attempt %d/%d): %s. Retrying in %ds...",
                province_id,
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
    pihps_province_id: int,
    market_label: str,
    start_date: str,
    end_date: str,
) -> Path:
    """Save raw API response with province metadata to data/raw."""
    config.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output_path = (
        config.RAW_DATA_DIR / f"pihps_{province_code}_{market_label}_{end_date}.json"
    )

    wrapped = {
        "metadata": {
            "source": "pihps",
            "market_type": market_label,
            "province_code": province_code,
            "pihps_province_id": pihps_province_id,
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


def run_pihps_ingestion(
    lookback_days: int = config.DEFAULT_LOOKBACK_DAYS,
    provinces: Sequence[dict[str, str | int]] = config.PROVINCES,
) -> list[Path]:
    """Pull daily prices for all active provinces and configured PIHPS market types."""
    end_dt = datetime.now(timezone(timedelta(hours=8))).date()
    start_dt = end_dt - timedelta(days=lookback_days)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    timeout = httpx.Timeout(config.READ_TIMEOUT_SEC, connect=config.CONNECT_TIMEOUT_SEC)
    saved_files: list[Path] = []
    failed_tasks: list[str] = []

    tasks = [
        (str(prov["code"]), int(prov["pihps_id"]), str(prov["name"]), mlabel, mid)
        for prov in provinces
        for mlabel, mid in config.PIHPS_MARKET_TYPES.items()
    ]

    with httpx.Client(headers=config.PIHPS_HEADERS, timeout=timeout) as client:
        # Warm up the F5 BIG-IP session cookie so the API GET is not served the
        # HTML shell. The warmup response itself is expected to be HTML; we
        # only need the Set-Cookie, which httpx.Client stores automatically.
        client.get(config.PIHPS_PAGE_URL)
        for idx, (prov_code, pihps_id, prov_name, market_label, market_type_id) in enumerate(tasks):
            logger.info(
                "Fetching PIHPS %s [%s] %s (%s to %s)...",
                prov_name,
                prov_code,
                market_label,
                start_str,
                end_str,
            )
            try:
                payload = fetch_pihps_market(
                    client, pihps_id, market_type_id, start_str, end_str
                )
                output_path = save_raw_json(
                    payload, prov_code, pihps_id, market_label, start_str, end_str
                )
                row_count = len(payload.get("data", []))
                logger.info("Saved %d rows to %s", row_count, output_path.name)
                saved_files.append(output_path)
            except Exception:
                logger.exception(
                    "PIHPS ingestion failed for province=%s (%s) market=%s",
                    prov_code,
                    prov_name,
                    market_label,
                )
                failed_tasks.append(f"{prov_code}:{market_label}")

            if idx < len(tasks) - 1:
                time.sleep(config.REQUEST_DELAY_SECONDS)

    if failed_tasks:
        logger.warning("PIHPS partial failures: %s", ", ".join(failed_tasks))
    if not saved_files:
        raise RuntimeError("PIHPS ingestion failed for all active provinces.")

    return saved_files


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    run_pihps_ingestion()
