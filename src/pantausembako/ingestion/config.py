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
REQUEST_DELAY_SECONDS = 1.0
DEFAULT_LOOKBACK_DAYS = 14

BASE_HEADERS: dict[str, str] = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
}

# ==========================================
# 2. ACTIVE PROVINCES (BPS CODE <-> PIHPS ID)
# ==========================================
DEFAULT_PROVINCE_CODE = "73"

PROVINCES: tuple[dict[str, str | int], ...] = (
    {"code": "73", "slug": "sulsel", "name": "Sulawesi Selatan", "pihps_id": 26},
    {"code": "31", "slug": "dki_jakarta", "name": "DKI Jakarta", "pihps_id": 13},
    {"code": "32", "slug": "jawa_barat", "name": "Jawa Barat", "pihps_id": 12},
    {"code": "33", "slug": "jawa_tengah", "name": "Jawa Tengah", "pihps_id": 14},
    {"code": "35", "slug": "jawa_timur", "name": "Jawa Timur", "pihps_id": 16},
    {"code": "12", "slug": "sumatera_utara", "name": "Sumatera Utara", "pihps_id": 2},
)

PIHPS_PROVINCE_TO_BPS: dict[int, str] = {
    int(p["pihps_id"]): str(p["code"]) for p in PROVINCES
}

# ==========================================
# 3. PIHPS SETTINGS (HTTP GET)
# ==========================================
PIHPS_URL = "https://www.bi.go.id/hargapangan/WebSite/TabelHarga/GetGridDataDaerah"
# Frontend page that issues the F5 BIG-IP session cookie (TS*). bi.go.id's WAF
# serves a static HTML shell to datacenter IPs that call the API without this
# cookie; a single warmup GET obtains it and httpx.Client persists it.
PIHPS_PAGE_URL = "https://www.bi.go.id/hargapangan/"
PIHPS_HEADERS: dict[str, str] = {
    **BASE_HEADERS,
    "Accept": "application/json",
}
PIHPS_METHOD = "GET"
PIHPS_REPORT_TYPE = 1  # Daily report
PIHPS_MARKET_TYPES: dict[str, int] = {
    "traditional_market": 1,
    "big_market": 3,
}

# ==========================================
# 4. SP2KP SETTINGS (HTTP POST FORMDATA)
# ==========================================
SP2KP_URL = "https://api-sp2kp.kemendag.go.id/report/api/average-price/export-area-daily-json"
# NOTE: Do not set Content-Type manually so httpx generates the FormData boundary
SP2KP_HEADERS: dict[str, str] = {
    **BASE_HEADERS,
    "Accept": "application/json",
}
# Static FormData fields; kode_provinsi, start_date, and end_date are injected per run
SP2KP_BASE_FORM_DATA: dict[str, str] = {
    "level": "1",
    "variant_ids": "",
    "kode_kab_kota": "",
    "pasar_id": "",
    "skip_sat_sun": "true",
    "tipe_komoditas": "1",
}
