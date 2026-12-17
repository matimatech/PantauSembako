from pathlib import Path

# ==========================================
# 1. GENERAL SETTINGS (PATHS & HTTP)
# ==========================================
# parents[3] maps from: root/src/pantausembako/ingestion/config.py -> root
ROOT_DIR = Path(__file__).resolve().parents[3]
RAW_DATA_DIR = ROOT_DIR / "data" / "raw"
LOG_DIR = ROOT_DIR / "data" / "logs"

CONNECT_TIMEOUT_SEC = 5.0
READ_TIMEOUT_SEC = 15.0
MAX_RETRIES = 3
REQUEST_DELAY_SECONDS = 1.5
DEFAULT_LOOKBACK_DAYS = 14

BASE_HEADERS: dict[str, str] = {
    "User-Agent": "PantauSembako/1.0",
}

# ==========================================
# 2. PIHPS SETTINGS (HTTP GET)
# ==========================================
PIHPS_URL = "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah"
PIHPS_HEADERS: dict[str, str] = {
    **BASE_HEADERS,
    "Accept": "application/json",
}
PIHPS_METHOD = "GET"
PIHPS_PROVINCE_CODE = 26  # Sulawesi Selatan
PIHPS_REPORT_TYPE = 1     # Daily report
PIHPS_MARKET_TYPES: dict[str, int] = {
    "traditional_market": 1,
    "big_market": 3,
}

# ==========================================
# 3. SP2KP SETTINGS (HTTP POST FORMDATA)
# ==========================================
SP2KP_URL = "https://api-sp2kp.kemendag.go.id/report/api/average-price/export-area-daily-json"
# NOTE: Do not set Content-Type manually so httpx generates the FormData boundary
SP2KP_HEADERS: dict[str, str] = {
    **BASE_HEADERS,
    "Accept": "application/json",
}
# Static FormData fields; start_date and end_date are injected dynamically at runtime
SP2KP_BASE_FORM_DATA: dict[str, str] = {
    "level": "1",
    "variant_ids": "",
    "kode_provinsi": "73",  # Sulawesi Selatan (BPS code)
    "kode_kab_kota": "",
    "pasar_id": "",
    "skip_sat_sun": "true",
    "tipe_komoditas": "1",
}
