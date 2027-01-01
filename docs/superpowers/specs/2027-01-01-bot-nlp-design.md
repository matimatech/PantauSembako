# Design: Telegram Bot NLP Layer for PantauSembako

## Intent and Why

Pemilik warung/UMKM yang memakai bot Telegram PantauSembako sering tidak hafal
slash command (`/harga`, `/hemat`, `/peringatan`, `/cek`). Mereka ingin cukup
mengetik bahasa natural seperti "harga cabai di sulsel berapa?" atau "di mana
beras paling murah?" dan bot memahami maksudnya.

Tujuan: menambah layer NLP rule-based yang memetakan pesan natural ke intent +
entitas (komoditas, provinsi, periode), lalu merutekan ke handler yang sesuai.
Sebagai bagian dari pekerjaan ini, bot juga mendapat kemampuan baru: perbandingan
harga lintas provinsi (termurah, termahal, side-by-side).

## Goals

- User bisa ngetik bahasa natural (tanpa `/`) dan bot merespons dengan informasi
  harga yang relevan.
- Bot mengenali 9 komoditas yang ada di schema (termasuk yang belum punya data
  harian — dijawab ramah "belum dipantau").
- Bot mengenali 6 provinsi aktif + alias sehari-hari (sulsel, makassar, jkt, dst).
- Bot mengenali periode waktu (hari ini, kemarin, minggu ini, bulan ini).
- 4 intent baru tersedia: price_change, compare_provinces, cheapest_province,
  most_expensive_province.
- Slash command lama tetap berfungsi persis seperti sekarang (zero regression).
- Zero dependency baru — pure Python stdlib.
- Tests mencakup parser: intent detection + entity extraction.

## Non-Goals

- Tidak memakai LLM API (OpenAI/Gemini) atau library NLP berat (spacy,
  transformers). Rule-based saja.
- Tidak menangani typo dengan fuzzy matching (rapidfuzz). Bisa di-upgrade nanti
  kalau ada bukti user nyata sering typo.
- Tidak mengubah schema DB, pipeline ingestion, atau web dashboard.
- Tidak mengubah format pesan slash command yang sudah ada.
- Tidak menangani multi-turn conversation / context (setiap pesan independen).

## Anti-Goals

- Bot tidak menggantikan slash command — keduanya coexist.
- Tidak menambah komoditas/provinsi baru ke DB.
- Tidak menambah dependency eksternal apa pun.

## Constraints

- Python 3.11+ (sesuai `pyproject.toml`).
- Database PostgreSQL 16 yang sudah ada, via `psycopg`.
- Bot polling loop di `bot/polling.py` — synchronous, long-polling via `httpx`.
- Komoditas di DB: 9 slug (beras_medium, cabai_rawit_merah, bawang_merah,
  bawang_putih, telur_ayam_ras, minyak_goreng_curah, daging_sapi,
  daging_ayam_ras, gula_pasir).
- Provinsi aktif: 6 (Sulsel, DKI Jakarta, Jawa Barat, Jawa Tengah, Jawa Timur,
  Sumatera Utara).

## Approaches

### Approach A (dipilih): Pure rule-based keyword + alias dict lookup

**Cara kerja:**

1. **Normalisasi** — lowercase, strip, collapse whitespace.
2. **Intent detection** — scan kalimat cari keyword sinyal (urutan prioritas):
   - "di mana ... paling murah" / "termurah" → `cheapest_province`
   - "di mana ... paling mahal" / "termahal" → `most_expensive_province`
   - "banding" / "vs" / "dibanding" / "vs" → `compare_provinces`
   - "naik" / "turun" / "lonjakan" / "melonjak" / "peringatan" → `price_change`
   - "hemat" / "untung" / "grosir" → `savings`
   - "naik/turun" tanpa komoditas → `alerts`
   - "provinsi" / "daerah" / "area" → `list_provinces`
   - "bantu" / "cara" / "help" → `help`
   - fallback: kalau ada komoditas terdeteksi → `price_check`; else `unknown`
3. **Entity extraction** — cari token/frasa yang match alias map:
   - Komoditas: match alias → dapatkan canonical slug.
   - Provinsi: match alias → dapatkan code + name. Bisa 2 provinsi (untuk
     compare).
   - Periode: match alias → dapatkan jumlah hari.
4. **Output:** `ParseResult(intent, commodity_slug?, province?, province2?,
   period_days?)` → route ke handler.

**Trade-off:**
- ✅ Zero dependency, predictable, gampang test, gampang debug.
- ✅ Cukup untuk cakupan kalimat natural sempit (bahasa UMKM soal harga dapur).
- ❌ Kaku — typo/fragment tidak ditoleransi. Fallback ke `help` / saran.

### Approach B (drop): Rule-based + fuzzy matching (rapidfuzz)

Sama kayak A, tapi pakai `rapidfuzz` buat toleransi typo.

**Kenapa drop:** belum ada data trafik user buat justify tambahan dependency.
Upgrade A→B gampang kalau nanti typo jadi masalah nyata. Premature untuk MVP.

### Approach C (drop): LLM-based (OpenAI/Gemini API)

Call LLM API buat intent classification + entity extraction.

**Kenapa drop:** butuh API key, biaya per request, latency 1-3 detik, dependency
berat. Overengineering untuk scope "UMKM nanyain harga bahan dapur".

## Parts of the How

### 1. NLP Module (`src/pantausembako/nlp/`)

**`entities.py`** — reuse dari scaffolding `feat/tanya-sembako-nlp` dengan
penyesuaian:
- `EXTRA_COMMODITY_ALIASES` — 9 komoditas, sudah cocok dengan schema.
- `EXTRA_PROVINCE_ALIASES` — 6 provinsi, sudah cocok dengan `PROVINCES` di
  `ingestion/config.py`.
- `AMBIGUOUS_COMMODITIES` — "bawang" (merah/putih), "daging" (sapi/ayam). Dipakai
  saat user ngetik ambigu: bot tanya klarifikasi.
- `PERIOD_ALIASES` — 1/2/7/14/30 hari.
- `build_alias_map()` helper — build alias dict dari canonical items + extra.

**`intents.py`** — reuse dari scaffolding. Enum `Intent` dengan 11 nilai:
`price_check`, `price_change`, `compare_provinces`, `cheapest_province`,
`most_expensive_province`, `trend`, `savings`, `alerts`, `list_provinces`,
`help`, `unknown`. Drop `trend` dari routing (merge ke `price_check`).

**`parser.py`** (baru) — bagian utama:
- `ParseResult` dataclass: `intent`, `commodity_slug?`, `province_code?`,
  `province_code2?`, `period_days?`, `message?`. Field `message?` dipakai untuk
  klarifikasi: kalau parser deteksi komoditas ambigu ("bawang" → merah/putih,
  "daging" → sapi/ayam), isi `message` dengan pertanyaan klarifikasi. Dispatcher
  cek: kalau `message` ada, langsung return string itu, skip handler.
- `parse(text: str) -> ParseResult` — entry point. Urutan:
  1. Normalisasi (lowercase, strip, collapse whitespace).
  2. Extract entitas (komoditas, provinsi, periode) via alias lookup.
  3. Detect intent via keyword priority order.
  4. Resolve ambiguous commodity (kalau "bawang" dan ada 2 kandidat, isi field
     `message` dengan pertanyaan klarifikasi — "bawang merah atau putih yang lo
     maksud?"). Dispatcher cek `message` dulu sebelum route ke handler.
  5. Return `ParseResult`.

### 2. Database Queries (`src/pantausembako/web/queries.py`)

Tambah 3 fungsi query baru:

- `fetch_commodity_prices_across_provinces(commodity_slug)` — ambil harga 1
  komoditas di semua provinsi aktif untuk tanggal terbaru. Return list of
  `{province_code, province_name, price_idr, price_date}`. Untuk intent
  `cheapest_province` & `most_expensive_province`.
  - **Price series: PIHPS traditional_market retail** (`source='pihps'`,
    `market_type='traditional_market'`) — paling relevan buat warung/UMKM yang
    beli di pasar tradisional. Filter source eksplisit, jangan COALESCE antar
    source (mencegah NULL SP2KP mengacaukan ranking).
  - Latest-date-only per province (bukan agregat period). `period_days` param
    tidak dipakai di query ini — parser tetap ekstrak period untuk intent lain.
- `fetch_price_change(commodity_slug?, province_code?)` — ambil perubahan harga
  hari ini vs kemarin (`pct_vs_prev_day` dari `v_daily_price_metrics`). Reuse
  view yang sudah ada. Untuk intent `price_change`.
  - **Metric: prev-day** (`pct_vs_prev_day`), bukan MA7. Alasan: lebih intuitif
    buat UMKM ("naik dari kemarin"), dan MA7 sudah ada di detail `/cek`.

Catatan: `compare_provinces` butuh harga 2 provinsi untuk 1 komoditas. Pakai
query cross-province yang sama dengan `cheapest` lalu filter 2 provinsi yang
diminta. Lebih sederhana daripada 2x call `fetch_dashboard_summary`.

### 3. Bot Formatter (`src/pantausembako/bot/notifier.py`)

Tambah 2-3 formatter baru:
- `format_cheapest_province_message(commodity, prices)` — urutan provinsi dari
  harga termurah ke termahal.
- `format_compare_provinces_message(commodity, prov1, prov2)` — side-by-side
  2 provinsi.
- `format_price_change_message(...)` — ringkasan naik/turun.

Formatter untuk komoditas yang belum ada data di DB: jawab ramah "belum
dipantau, yang aktif: cabai, bawang merah, ..." (reuse pattern dari
`format_commodity_check_message` yang sudah ada).

### 4. Bot Routing (`src/pantausembako/bot/polling.py`)

Modifikasi `handle_command()`:
- Jika pesan diawali `/` → routing lama (slash command) — tidak berubah.
- Jika tidak → lewat `nlp.parser.parse(text)` → route ke handler berdasarkan
  `ParseResult.intent`.

Dispatch table: map `Intent` → handler function. Handler call query +
formatter, return string reply.

### 5. Tests (`tests/test_nlp_parser.py`)

Framework: `pytest` (perlu add ke dev dependencies di `pyproject.toml`).

Test cases:
- Intent detection: "harga cabai sulsel" → `price_check`; "di mana beras
  termurah" → `cheapest_province`; "bandingkan cabai sulsel vs jakarta" →
  `compare_provinces`; "cabai naik berapa" → `price_change`.
- Entity extraction: "cabai" → `cabai_rawit_merah`; "sulsel" → province code
  `73`; "minggu ini" → `period_days=7`.
- Ambiguity: "bawang" → klarifikasi.
- Fallback: "halo" → `help`; "asdfgh" → `unknown`.
- Komoditas belum ada data: tetap terdeteksi sebagai komoditas (parser tidak
  filter berdasar ketersediaan data — itu urusan formatter).

## What's Left to the Builder

- Urutan prioritas keyword intent detection (kalau user ngetik "harga cabai
  termurah" — apakah `price_check` atau `cheapest_province`?). Builder tentukan
  urutan yang masuk akal, dokumentasikan di code.
- Cara deteksi 2 provinsi untuk `compare_provinces` (apakah setelah kata "vs"
  / "dibanding", atau scan semua token provinsi?). Builder pilih yang lebih
  robust.
- Detail format pesan formatter baru (ikuti gaya formatter yang sudah ada di
  `notifier.py` — bahasa sehari-hari, singkat, emoji minimal).
- Threshold period: kalau user ngetik "kemarin" tapi tidak ada komoditas,
  apakah `price_change` semua komoditas atau `help`? Builder putuskan.
- Nama dataclass field dan signature fungsi query baru.
