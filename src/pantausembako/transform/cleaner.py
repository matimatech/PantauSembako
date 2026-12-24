"""Clean and normalize raw PIHPS and SP2KP JSON files into uniform daily records."""

from datetime import date, datetime
import json
from pathlib import Path
from typing import Any

from pantausembako.ingestion.config import PIHPS_PROVINCE_TO_BPS, RAW_DATA_DIR

# Scenario 1 MVP commodities mapped across both official sources
PIHPS_TO_SLUG: dict[str, str] = {
    "Beras Kualitas Medium I": "beras_medium",
    "Cabai Rawit Merah": "cabai_rawit_merah",
    "Bawang Merah Ukuran Sedang": "bawang_merah",
    "Telur Ayam Ras Segar": "telur_ayam_ras",
    "Minyak Goreng Curah": "minyak_goreng_curah",
    "Daging Sapi Kualitas 1": "daging_sapi",
    "Daging Ayam Ras Segar": "daging_ayam_ras",
    "Bawang Putih Ukuran Sedang": "bawang_putih",
    "Gula Pasir Lokal": "gula_pasir",
}

SP2KP_TO_SLUG: dict[int, str] = {
    52: "beras_medium",
    10: "cabai_rawit_merah",
    13: "bawang_merah",
    25: "telur_ayam_ras",
    16: "minyak_goreng_curah",
    19: "daging_sapi",      # Daging Sapi Paha Belakang
    27: "daging_ayam_ras",  # Daging Ayam Ras
    38: "bawang_putih",     # Bawang Putih Honan
    14: "gula_pasir",       # Gula Pasir Curah
}


def parse_price(value: Any) -> int | None:
    """Convert raw price (formatted string or int) to positive IDR integer or None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        price = int(round(value))
        return price if price > 0 else None

    cleaned = str(value).strip().replace(",", "").replace(".", "")
    if not cleaned or cleaned == "-":
        return None
    try:
        price = int(cleaned)
    except ValueError:
        return None
    return price if price > 0 else None


def clean_pihps_file(file_path: Path) -> list[dict[str, Any]]:
    """Unpivot one raw PIHPS JSON file into normalized long-format price records."""
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    meta = raw.get("metadata", {})
    market_type = str(meta.get("market_type", "unknown"))
    raw_prov = meta.get("province_code")
    if isinstance(raw_prov, int):
        province_code = PIHPS_PROVINCE_TO_BPS.get(raw_prov, str(raw_prov))
    else:
        province_code = str(raw_prov)

    records: list[dict[str, Any]] = []
    for row in raw.get("payload", {}).get("data", []):
        if row.get("level") != 2:
            continue

        name = str(row.get("name", "")).strip()
        slug = PIHPS_TO_SLUG.get(name)
        if not slug:
            continue

        for key, raw_price in row.items():
            try:
                price_date = datetime.strptime(key, "%d/%m/%Y").date()
            except ValueError:
                continue

            records.append(
                {
                    "price_date": price_date,
                    "commodity_slug": slug,
                    "source": "pihps",
                    "market_type": market_type,
                    "province_code": province_code,
                    "price_idr": parse_price(raw_price),
                }
            )
    return records


def clean_sp2kp_file(file_path: Path) -> list[dict[str, Any]]:
    """Flatten one raw SP2KP JSON file into normalized long-format price records."""
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    meta = raw.get("metadata", {})
    province_code = str(meta.get("province_code", ""))

    records: list[dict[str, Any]] = []
    for item in raw.get("payload", {}).get("data", []):
        slug = SP2KP_TO_SLUG.get(item.get("variant_id"))
        if not slug:
            continue

        for entry in item.get("daftarHarga", []):
            raw_date = entry.get("date")
            if not raw_date:
                continue
            price_date = date.fromisoformat(raw_date)

            records.append(
                {
                    "price_date": price_date,
                    "commodity_slug": slug,
                    "source": "sp2kp",
                    "market_type": "retail_province",
                    "province_code": province_code,
                    "price_idr": parse_price(entry.get("harga")),
                }
            )
    return records


def clean_raw_dir(
    raw_dir: Path = RAW_DATA_DIR,
    target_date: str | None = None,
) -> list[dict[str, Any]]:
    """Clean all matching raw JSON files in raw_dir and combine them into one list."""
    pattern = f"*_{target_date}.json" if target_date else "*.json"
    records: list[dict[str, Any]] = []

    for file_path in sorted(raw_dir.glob(pattern)):
        if file_path.name.startswith("pihps_"):
            records.extend(clean_pihps_file(file_path))
        elif file_path.name.startswith("sp2kp_"):
            records.extend(clean_sp2kp_file(file_path))

    return records


if __name__ == "__main__":
    rows = clean_raw_dir()
    by_province: dict[str, int] = {}
    by_source: dict[str, int] = {}
    null_prices = 0
    for row in rows:
        prov = row["province_code"]
        by_province[prov] = by_province.get(prov, 0) + 1
        key = f"{row['source']}:{row['market_type']}"
        by_source[key] = by_source.get(key, 0) + 1
        if row["price_idr"] is None:
            null_prices += 1

    print(f"Total cleaned records: {len(rows)} (NULL prices: {null_prices})")
    print("By province:")
    for prov, count in sorted(by_province.items()):
        print(f"  - {prov}: {count} rows")
    print("By source:")
    for key, count in sorted(by_source.items()):
        print(f"  - {key}: {count} rows")
    print("\nSample records:")
    for sample in rows[:5]:
        print(" ", sample)
